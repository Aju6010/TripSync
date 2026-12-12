/* Accessible Enter-key form submission shared by text inputs and the concierge. */
(function attachKeyboardModule(root, factory) {
  const keyboard = factory();
  if (typeof module === 'object' && module.exports) module.exports = keyboard;
  if (root) root.TripSyncKeyboard = keyboard;
})(typeof globalThis === 'undefined' ? this : globalThis, function createKeyboardModule() {
  function formFor(event) {
    const target = event.target;
    return target && typeof target.closest === 'function' ? target.closest('form') : null;
  }

  function shouldSubmit(event) {
    if (event.key !== 'Enter' || event.shiftKey || event.isComposing || event.repeat) return false;
    const target = event.target;
    const form = formFor(event);
    if (!form || form.dataset?.submitting === 'true' || typeof target.matches !== 'function') return false;
    if (target.matches('textarea')) return form.dataset?.form === 'concierge';
    return target.matches('input:not([type=button]):not([type=submit]):not([type=reset]):not([type=checkbox]):not([type=radio]):not([type=file])');
  }

  function handle(event) {
    if (!shouldSubmit(event)) return false;
    event.preventDefault();
    formFor(event).requestSubmit();
    return true;
  }

  function attach(target) {
    target.addEventListener('keydown', handle);
  }

  return { shouldSubmit, handle, attach };
});
