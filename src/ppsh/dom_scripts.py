"""Shared browser-side JavaScript snippets for DOM snapshot capture and candidate scanning."""

from __future__ import annotations

CAPTURE_ELEMENT_JS = """
(el, opts) => {
  const depth = opts.depth || 3;
  const getAttributes = (element) => {
    const attrs = {};
    for (const attr of Array.from(element.attributes)) {
      attrs[attr.name] = attr.value;
    }
    return attrs;
  };
  const getParentChain = (element, maxDepth) => {
    const chain = [];
    let current = element.parentElement;
    let d = 0;
    while (current && current !== document.body && d < maxDepth) {
      chain.push({
        tagName: current.tagName.toLowerCase(),
        id: current.id || null,
        classes: Array.from(current.classList),
      });
      current = current.parentElement;
      d++;
    }
    return chain;
  };
  const getSiblings = (element, direction, count) => {
    const siblings = [];
    let current = direction === 'prev' ? element.previousElementSibling : element.nextElementSibling;
    let i = 0;
    while (current && i < count) {
      siblings.push({
        tagName: current.tagName.toLowerCase(),
        textContent: (current.textContent || '').trim().substring(0, 100),
        id: current.id || null,
      });
      current = direction === 'prev' ? current.previousElementSibling : current.nextElementSibling;
      i++;
    }
    return siblings;
  };
  const parent = el.parentElement;
  const childIndex = parent ? Array.from(parent.children).indexOf(el) : 0;
  const siblingCount = parent ? parent.children.length : 1;
  const rect = el.getBoundingClientRect();
  return {
    tagName: el.tagName.toLowerCase(),
    textContent: (el.textContent || '').trim().substring(0, 500),
    attributes: getAttributes(el),
    domContext: {
      parentChain: getParentChain(el, depth),
      previousSiblings: getSiblings(el, 'prev', 3),
      nextSiblings: getSiblings(el, 'next', 3),
      childIndex,
      siblingCount,
    },
    boundingBox: {
      x: rect.x + window.scrollX,
      y: rect.y + window.scrollY,
      width: rect.width,
      height: rect.height,
      viewportWidth: window.innerWidth,
      viewportHeight: window.innerHeight,
    },
    ariaRole: el.getAttribute('role'),
    ariaLabel: el.getAttribute('aria-label'),
  };
}
"""

SCAN_CANDIDATES_JS = """
(opts) => {
  const tags = opts.tags || [];
  const depth = opts.depth || 3;
  const maxCandidates = opts.maxCandidates || 200;
  const allowEmptyBoxes = !!opts.allowEmptyBoxes;
  const BS = String.fromCharCode(92);
  const DQ = String.fromCharCode(34);

  const escapeCss = (value) => {
    if (typeof CSS !== 'undefined' && typeof CSS.escape === 'function') {
      return CSS.escape(value);
    }
    return String(value).replace(/[^a-zA-Z0-9_-]/g, (ch) => BS + ch);
  };

  const escapeAttr = (value) => String(value).split(BS).join(BS + BS).split(DQ).join(BS + DQ);

  const buildSelector = (el) => {
    const tag = el.tagName.toLowerCase();
    const testId = el.getAttribute('data-testid') || el.getAttribute('data-test-id');
    if (testId) {
      const attr = el.hasAttribute('data-testid') ? 'data-testid' : 'data-test-id';
      const sel = '[' + attr + '=' + DQ + escapeAttr(testId) + DQ + ']';
      if (document.querySelectorAll(sel).length === 1) return sel;
    }
    if (el.id) {
      const sel = '#' + escapeCss(el.id);
      try {
        if (document.querySelectorAll(sel).length === 1) return sel;
      } catch (e) {}
    }
    const name = el.getAttribute('name');
    if (name) {
      const sel = tag + '[name=' + DQ + escapeAttr(name) + DQ + ']';
      if (document.querySelectorAll(sel).length === 1) return sel;
    }
    const ariaLabel = el.getAttribute('aria-label');
    if (ariaLabel) {
      const sel = tag + '[aria-label=' + DQ + escapeAttr(ariaLabel) + DQ + ']';
      if (document.querySelectorAll(sel).length === 1) return sel;
    }
    const parts = [];
    let cur = el;
    while (cur && cur !== document.body && parts.length < 5) {
      const curTag = cur.tagName.toLowerCase();
      if (cur.id) {
        parts.unshift('#' + escapeCss(cur.id));
        break;
      }
      const parent = cur.parentElement;
      if (!parent) {
        parts.unshift(curTag);
        break;
      }
      const sameTag = Array.from(parent.children).filter((c) => c.tagName === cur.tagName);
      if (sameTag.length === 1) {
        parts.unshift(curTag);
      } else {
        const idx = sameTag.indexOf(cur) + 1;
        parts.unshift(curTag + ':nth-of-type(' + idx + ')');
      }
      cur = parent;
    }
    return parts.join(' > ');
  };

  const getAttributes = (element) => {
    const attrs = {};
    for (const attr of Array.from(element.attributes)) {
      attrs[attr.name] = attr.value;
    }
    return attrs;
  };

  const getParentChain = (element, maxDepth) => {
    const chain = [];
    let current = element.parentElement;
    let d = 0;
    while (current && current !== document.body && d < maxDepth) {
      chain.push({
        tagName: current.tagName.toLowerCase(),
        id: current.id || null,
        classes: Array.from(current.classList),
      });
      current = current.parentElement;
      d++;
    }
    return chain;
  };

  const getSiblings = (element, direction, count) => {
    const siblings = [];
    let current = direction === 'prev' ? element.previousElementSibling : element.nextElementSibling;
    let i = 0;
    while (current && i < count) {
      siblings.push({
        tagName: current.tagName.toLowerCase(),
        textContent: (current.textContent || '').trim().substring(0, 100),
        id: current.id || null,
      });
      current = direction === 'prev' ? current.previousElementSibling : current.nextElementSibling;
      i++;
    }
    return siblings;
  };

  const seen = new Set();
  const elements = [];
  for (const tag of tags) {
    for (const el of Array.from(document.querySelectorAll(tag))) {
      if (!seen.has(el)) {
        seen.add(el);
        elements.push(el);
      }
    }
  }
  if (elements.length === 0) {
    for (const el of Array.from(document.querySelectorAll('button, a, input, textarea, select, [role]'))) {
      if (!seen.has(el)) {
        seen.add(el);
        elements.push(el);
      }
    }
  }

  const results = [];
  for (const el of elements) {
    if (results.length >= maxCandidates) break;
    const style = window.getComputedStyle(el);
    if (style.display === 'none' || style.visibility === 'hidden') continue;
    const rect = el.getBoundingClientRect();
    if (!allowEmptyBoxes && rect.width === 0 && rect.height === 0) continue;

    const parent = el.parentElement;
    const childIndex = parent ? Array.from(parent.children).indexOf(el) : 0;
    const siblingCount = parent ? parent.children.length : 1;

    results.push({
      selector: buildSelector(el),
      tagName: el.tagName.toLowerCase(),
      textContent: (el.textContent || '').trim().substring(0, 500),
      attributes: getAttributes(el),
      domContext: {
        parentChain: getParentChain(el, depth),
        previousSiblings: getSiblings(el, 'prev', 3),
        nextSiblings: getSiblings(el, 'next', 3),
        childIndex,
        siblingCount,
      },
      boundingBox: {
        x: rect.x + window.scrollX,
        y: rect.y + window.scrollY,
        width: rect.width,
        height: rect.height,
        viewportWidth: window.innerWidth,
        viewportHeight: window.innerHeight,
      },
      ariaRole: el.getAttribute('role'),
      ariaLabel: el.getAttribute('aria-label'),
    });
  }
  return results;
}
"""
