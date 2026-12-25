// Small DOM helpers shared by every view.

export const byId = (id) => document.getElementById(id);

/**
 * Create an element. `dataset`, `attrs` and `on` set data-* values, attributes
 * and event listeners; every other option is assigned as a DOM property.
 */
export function createElement(tag, options = {}, children = []) {
  const { dataset = {}, attrs = {}, on = {}, ...props } = options;
  const node = document.createElement(tag);
  Object.assign(node, props);
  Object.assign(node.dataset, dataset);
  Object.entries(attrs).forEach(([name, value]) => node.setAttribute(name, value));
  Object.entries(on).forEach(([type, handler]) => node.addEventListener(type, handler));
  node.append(...children);
  return node;
}

export const ICONS = {
  edit: `
    <svg viewBox="0 0 24 24" width="16" height="16" aria-hidden="true">
      <path d="M4 20h4l10.5-10.5a2.1 2.1 0 0 0-3-3L5 17v3z" fill="none" stroke="currentColor" stroke-width="2" stroke-linejoin="round"/>
    </svg>
  `,
  dragHandle: `
    <svg viewBox="0 0 24 24" width="20" height="20">
      <circle cx="9" cy="6" r="1.5" fill="currentColor"/>
      <circle cx="15" cy="6" r="1.5" fill="currentColor"/>
      <circle cx="9" cy="12" r="1.5" fill="currentColor"/>
      <circle cx="15" cy="12" r="1.5" fill="currentColor"/>
      <circle cx="9" cy="18" r="1.5" fill="currentColor"/>
      <circle cx="15" cy="18" r="1.5" fill="currentColor"/>
    </svg>
  `,
};
