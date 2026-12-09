import { useSyncExternalStore } from "react";

const subscribe = () => () => undefined;

/** True only after client hydration; used to keep forms inert until JavaScript handles them. */
export function useHydrated(): boolean {
  return useSyncExternalStore(
    subscribe,
    () => true,
    () => false,
  );
}
