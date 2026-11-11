/* Model/lifecycle bridges only. Rendering belongs to annotation-pointer.js. */
(function (global) {
  'use strict';
  const bridges = new WeakMap();
  const need = (value, name) => { if (typeof value !== 'function') throw new Error('AnnotationAdapters: missing hook ' + name); return value; };
  const valueOf = value => typeof value === 'function' ? value() : value;
  const element = value => { const node = valueOf(value); return node && node.nodeType === 1 ? node : null; };
  const platform = value => /^(h5|app|mobile)$/i.test(String(value)) ? 'H5' : 'Web';
  const mode = value => value === 'review' ? 'review' : 'browse';
  function byData(scope, attribute, value) {
    if (!scope) return null;
    return [...scope.querySelectorAll('[' + attribute + ']')].find(node => node.getAttribute(attribute) === String(value)) || null;
  }
  function sandbox(options) {
    const o = options || {};
    const model = o.model;
    if (!model || !Array.isArray(model.surfaces)) throw new Error('AnnotationAdapters.sandbox: model.surfaces is required');
    const getState = need(o.getState, 'getState');
    const doc = o.document || global.document;
    const current = () => model.surfaces.find(s => s.id === getState().surfaceId) || null;
    const product = () => element(o.product) || doc.getElementById('preview-content');
    const currentRoot = () => byData(product(), 'data-surface-id', getState().surfaceId);
    const index = new Map(model.surfaces.flatMap(s => s.requirements || []).map((r, i) => [r.id, i]));
    function target(r, surface) {
      if (o.getTarget) return o.getTarget(r, surface);
      const node = byData(currentRoot(), 'data-od-id', r.moduleOdId);
      return node?.closest('[data-surface-id]')?.getAttribute('data-surface-id') === surface.id ? node : null;
    }
    function record(r, surface) {
      if (o.getDoc) return o.getDoc(r, surface);
      const list = doc.getElementById('requirement-list');
      const explicit = byData(list, 'data-requirement-id', r.id);
      if (explicit) return explicit;
      if (typeof global.makeOdId === 'function') {
        const id = global.makeOdId('requirement', r.id, index.get(r.id));
        const node = byData(list, 'data-od-id', id);
        if (node) return node;
      }
      return getState().requirementId === r.id ? list?.querySelector('.requirement-card.is-selected') || null : null;
    }
    const config = {
      viewport: o.viewport || (() => doc.getElementById('preview-scroll')),
      frame: o.frame || currentRoot,
      getMode: () => mode(o.getMode ? o.getMode() : getState().viewMode),
      getPlatform: () => platform(o.getPlatform ? o.getPlatform() : getState().platform || current()?.platform),
      getScopeKey: o.getScopeKey || (() => [current()?.version || '', current()?.platform || '', current()?.id || ''].join('::')),
      getActiveId: () => o.getActiveId ? o.getActiveId() : getState().requirementId,
      getItems: () => {
        const surface = current();
        if (!surface) return [];
        const incremental = ['iteration', 'restoration'].includes(model.project?.projectKind) && surface.version === model.project?.versions?.[0];
        return (surface.requirements || []).map(r => ({
          id: r.id, number: typeof global.displayRequirementNumber === 'function'
            ? global.displayRequirementNumber(r.number)
            : (/^\d+$/.test(String(r.number)) ? String(Number(r.number)) : r.number), requirement: r, surface,
          target: () => target(r, surface), doc: () => record(r, surface),
          documentOnly: !r.moduleOdId || r.annotationMode === 'document-only' || r.coverageStatus === 'non-visual' || (incremental && !['new', 'changed'].includes(r.changeType))
        }));
      },
      bindDocs: o.bindDocs !== false
    };
    if (o.onSelect || o.selectRequirement) config.onSelect = (id, meta) => (o.onSelect || o.selectRequirement)(id, meta);
    if (o.revealTarget) config.revealTarget = o.revealTarget;
    if (o.revealDoc) config.revealDoc = o.revealDoc;
    return {...o, ...config};
  }
  function docs(options) {
    const o = options || {};
    ['getView', 'getPlatform', 'getMode', 'getDocs', 'getMap', 'getDoc'].forEach(name => need(o[name], name));
    if (!o.viewport || !o.frame) throw new Error('AnnotationAdapters.docs: viewport and frame are required');
    const viewData = () => {
      const view = o.getView(), allDocs = o.getDocs(), allMap = o.getMap();
      const data = allDocs?.[view] || allDocs;
      if (!data || !Array.isArray(data.ui)) throw new Error('AnnotationAdapters.docs: current DOCS view has no ui array');
      const map = Array.isArray(allMap) ? allMap : allMap?.[view] || [];
      if (!Array.isArray(map)) throw new Error('AnnotationAdapters.docs: current UIMAP must be an array');
      return {view, ui: data.ui, map};
    };
    const config = {
      viewport: o.viewport, frame: o.frame,
      getMode: () => mode(o.getMode()), getPlatform: () => platform(o.getPlatform()),
      getScopeKey: o.getScopeKey || (() => String(o.getView())),
      bindDocs: o.bindDocs !== false,
      getItems: () => {
        const {view, ui, map} = viewData();
        return ui.map((u, i) => {
          const m = map[i];
          return {
            id: String(view) + ':' + String(u.id ?? i + 1), number: u.number ?? i + 1, view, index: i,
            target: () => {
              if (!m) return null;
              if (m.target) return element(m.target);
              if (!m.sel) return null;
              const scope = element(o.product) || element(o.frame);
              if (!scope) return null;
              try { return scope.querySelector(m.sel); } catch { return null; }
            },
            doc: () => o.getDoc(view, i),
            documentOnly: !m || m.documentOnly === true || m.annotationMode === 'document-only' || (!m.sel && !m.target)
          };
        });
      }
    };
    if (o.getActiveId) config.getActiveId = o.getActiveId;
    if (o.onSelect) config.onSelect = o.onSelect;
    if (o.revealTarget) config.revealTarget = o.revealTarget;
    if (o.revealDoc) config.revealDoc = o.revealDoc;
    return {...o, ...config};
  }
  function core() {
    if (typeof global.AnnotationPointers?.create !== 'function') throw new Error('AnnotationAdapters: annotation-pointer.js must load first');
    return global.AnnotationPointers;
  }
  function installDocs(options) {
    const instance = core().create(docs(options));
    let unsubscribe = null, destroyed = false;
    try { if (options.subscribe) unsubscribe = need(options.subscribe, 'subscribe')(() => instance.refresh()); }
    catch (error) { instance.destroy(); throw error; }
    return {
      refresh: () => instance.refresh(), select: (id, meta) => instance.select(id, meta), inspect: () => instance.inspect(),
      destroy() { if (destroyed) return; destroyed = true; if (typeof unsubscribe === 'function') unsubscribe(); instance.destroy(); }
    };
  }
  function installSandbox(options) {
    const o = options || {}, doc = o.document || global.document;
    const previous = bridges.get(doc);
    if (previous) previous.destroy();
    const modelNode = doc.getElementById('sandbox-model');
    let model = o.model;
    if (!model && modelNode) { try { model = JSON.parse(modelNode.textContent); } catch { throw new Error('AnnotationAdapters.installSandbox: invalid #sandbox-model JSON'); } }
    const getState = o.getState || global.getSandboxState;
    need(getState, 'window.getSandboxState (or custom getState)');
    need(o.selectRequirement || global.selectRequirement, 'window.selectRequirement (or custom selectRequirement)');
    const viewport = o.viewport || (() => doc.getElementById('preview-scroll'));
    if (!element(viewport)) throw new Error('AnnotationAdapters.installSandbox: missing #preview-scroll (or custom viewport)');
    const frame = o.frame || (() => {
      const state = getState();
      const root = byData(doc.getElementById('preview-content'), 'data-surface-id', state.surfaceId);
      return platform(state.platform) === 'H5' ? doc.querySelector('.project-phone:not([hidden])') || root : root;
    });
    const names = ['renderMarkers', 'updateMarkerPositions', 'selectRequirement', 'selectSurface', 'setViewMode', 'setPlatform', 'setZoom', 'setPreviewScroll', 'renderAll'];
    const originals = new Map(names.map(name => [name, {own: Object.prototype.hasOwnProperty.call(global, name), value: global[name]}]));
    const nativeSelect = o.selectRequirement || originals.get('selectRequirement').value;
    const oldLayer = doc.getElementById('marker-layer');
    const oldAttrs = oldLayer ? ['hidden', 'inert', 'aria-hidden'].map(name => [name, oldLayer.getAttribute(name)]) : [];
    let instance, destroyed = false, nativeAlreadySelected = false, unsubscribe;
    const wrappers = new Map();
    const config = sandbox({...o, model, getState, viewport, frame, bindDocs: false,
      onSelect(id, meta) {
        if (!nativeAlreadySelected) nativeSelect.call(global, id);
        if (o.onSelect) o.onSelect(id, meta);
      }
    });
    instance = core().create(config);
    function refresh() { if (!destroyed) instance.refresh(); }
    function wrap(name, fn) { wrappers.set(name, fn); global[name] = fn; }
    const api = {
      refresh, select: (id, meta) => instance.select(id, meta), inspect: () => instance.inspect(),
      destroy() {
        if (destroyed) return;
        destroyed = true;
        if (typeof unsubscribe === 'function') unsubscribe();
        instance.destroy();
        wrappers.forEach((wrapped, name) => { if (global[name] === wrapped) { const old = originals.get(name); if (old.own) global[name] = old.value; else delete global[name]; } });
        if (oldLayer) oldAttrs.forEach(([name, value]) => value === null ? oldLayer.removeAttribute(name) : oldLayer.setAttribute(name, value));
        if (bridges.get(doc) === api) bridges.delete(doc);
        const renderNative = originals.get('renderMarkers').value;
        if (typeof renderNative === 'function') renderNative.call(global);
      }
    };
    try {
      if (oldLayer) { oldLayer.replaceChildren(); oldLayer.hidden = true; oldLayer.setAttribute('inert', ''); oldLayer.setAttribute('aria-hidden', 'true'); }
      wrap('renderMarkers', refresh); wrap('updateMarkerPositions', refresh);
      wrap('selectRequirement', function (id) {
        nativeAlreadySelected = true;
        try { const result = nativeSelect.apply(this, arguments); if (result !== false) instance.select(id, {source: 'doc'}); return result; }
        finally { nativeAlreadySelected = false; }
      });
      names.filter(name => !['renderMarkers', 'updateMarkerPositions', 'selectRequirement'].includes(name)).forEach(name => {
        const native = originals.get(name).value;
        if (typeof native === 'function') wrap(name, function () { const result = native.apply(this, arguments); refresh(); return result; });
      });
      if (o.subscribe) unsubscribe = need(o.subscribe, 'subscribe')(refresh);
      bridges.set(doc, api); refresh();
      return api;
    } catch (error) { api.destroy(); throw error; }
  }
  global.AnnotationAdapters = Object.freeze({sandbox, docs, installSandbox, installDocs});
})(window);
