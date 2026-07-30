// developer: Arunkumar.G
// datetime: 2026-07-30 17:02:39
"use client";

import { createContext, useCallback, useContext, useRef, useState } from "react";

type ToastState = { id: number; message: string } | null;

const ToastContext = createContext<{ showToast: (message: string) => void }>({
  showToast: () => {},
});

export function ToastProvider({ children }: { children: React.ReactNode }) {
  const [toast, setToast] = useState<ToastState>(null);
  const counter = useRef(0);

  const showToast = useCallback((message: string) => {
    counter.current += 1;
    const id = counter.current;
    setToast({ id, message });
    setTimeout(() => {
      setToast((current) => (current?.id === id ? null : current));
    }, 3000);
  }, []);

  return (
    <ToastContext.Provider value={{ showToast }}>
      {children}
      {toast && (
        <div key={toast.id} className="toast" role="status">
          {toast.message}
        </div>
      )}
    </ToastContext.Provider>
  );
}

export function useToast() {
  return useContext(ToastContext);
}
