import { toast } from 'react-toastify';
import type { Id, TypeOptions } from 'react-toastify';

type Kind = Extract<TypeOptions, 'success' | 'error' | 'info' | 'warning'>;
type Options = { id?: Id; autoClose?: number };

const closeAfter: Record<Kind, number> = { success: 4000, info: 5000, warning: 7000, error: 8000 };
const PENDING_DELAY = 350;
let last = { key: '', at: 0 };
// A "working" toast whose request has ended but whose outcome the page handler will word itself.
let waiting: Id | undefined;

// Shows one outcome. With an id, it replaces the toast already on screen with that id.
function show(kind: Kind, message: string, { id = waiting, autoClose = closeAfter[kind] }: Options = {}) {
  if (!message) return;
  if (id === waiting) waiting = undefined;
  const key = `${kind}:${message}`;
  // The API layer and a page handler can report the same failure; show it once.
  const repeated = last.key === key && Date.now() - last.at < 800;
  last = { key, at: Date.now() };
  if (id !== undefined && toast.isActive(id)) {
    toast.update(id, { render: message, type: kind, isLoading: false, autoClose, closeButton: true, closeOnClick: true });
  } else if (!repeated) {
    toast(message, { type: kind, autoClose, toastId: id });
  }
}

export const notify = {
  success: (message: string, options?: Options) => show('success', message, options),
  error: (message: string, options?: Options) => show('error', message, options),
  info: (message: string, options?: Options) => show('info', message, options),
  warning: (message: string, options?: Options) => show('warning', message, options),
  loading(message: string, id?: Id): Id {
    if (id !== undefined && toast.isActive(id)) {
      toast.update(id, { render: message, type: 'default', isLoading: true, autoClose: false, closeButton: false });
      return id;
    }
    return toast.loading(message, { toastId: id });
  },
};

// Shows "working" only when an action is slow, then turns that same toast into the outcome.
export function trackAction(pending?: string) {
  let id: Id | undefined;
  const timer = pending ? window.setTimeout(() => { id = toast.loading(pending); }, PENDING_DELAY) : undefined;
  const finish = (kind: Kind, message?: string) => {
    window.clearTimeout(timer);
    if (message) show(kind, message, { id });
    else if (id !== undefined) {
      const unfinished = id;
      waiting = unfinished;
      window.setTimeout(() => {
        if (waiting !== unfinished) return;
        waiting = undefined;
        toast.dismiss(unfinished);
      }, 100);
    }
  };
  return { success: (message?: string) => finish('success', message), error: (message?: string) => finish('error', message) };
}
