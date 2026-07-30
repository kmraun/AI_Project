// developer: Arunkumar.G
// datetime: 2026-07-30 17:02:39
"use client";

import { createContext, useContext, useState } from "react";

export type Role = "user" | "admin";

const RoleContext = createContext<{ role: Role; setRole: (role: Role) => void }>({
  role: "admin",
  setRole: () => {},
});

export function RoleProvider({ children }: { children: React.ReactNode }) {
  const [role, setRole] = useState<Role>("admin");
  return <RoleContext.Provider value={{ role, setRole }}>{children}</RoleContext.Provider>;
}

export function useRole() {
  return useContext(RoleContext);
}
