/**
 * Browser auto-translate (e.g. Chrome's Google Translate) replaces text nodes with <font>
 * elements. React then calls removeChild/insertBefore on nodes that moved and crashes
 * ("NotFoundError: Failed to execute 'removeChild'"). The app ships its own translations and
 * sets translate="no", but if a user translates anyway this guard makes those DOM calls
 * tolerant instead of fatal (§8 "Languages without a Google banner").
 * Background: martijnhols.nl/gists/everything-about-google-translate-crashing-react
 */
let installed = false;

export function installTranslateGuard(): void {
  if (installed || typeof Node !== "function" || !Node.prototype) return;
  installed = true;

  const originalRemoveChild = Node.prototype.removeChild;
  Node.prototype.removeChild = function guardedRemoveChild<T extends Node>(
    this: Node,
    child: T,
  ): T {
    if (child.parentNode !== this) {
      if (import.meta.env.DEV) console.warn("translate-guard: removeChild on a moved node");
      return child;
    }
    return originalRemoveChild.call(this, child) as T;
  };

  const originalInsertBefore = Node.prototype.insertBefore;
  Node.prototype.insertBefore = function guardedInsertBefore<T extends Node>(
    this: Node,
    newNode: T,
    referenceNode: Node | null,
  ): T {
    if (referenceNode && referenceNode.parentNode !== this) {
      if (import.meta.env.DEV) console.warn("translate-guard: insertBefore with a moved reference");
      return newNode;
    }
    return originalInsertBefore.call(this, newNode, referenceNode) as T;
  };
}
