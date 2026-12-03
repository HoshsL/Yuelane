import { apiDelete, apiGet, apiPatch, apiPost } from "./api";

export type Account = {
  user_id: number;
  handle: string;
  active: boolean;
  admin: boolean;
};

export type Deployment = {
  authentication_required: boolean;
  authenticated: boolean;
  administration_enabled: boolean;
  can_administer: boolean;
  account: Account | null;
};

export const loadDeployment = () => apiGet<Deployment>("/deployment");
export const signIn = (handle: string, password: string) =>
  apiPost<Deployment>("/auth/session", { handle, password });
export const signOut = () => apiDelete<void>("/auth/session");
export const listAccounts = () => apiGet<Account[]>("/admin/accounts");
export const addAccount = (handle: string, password: string) => apiPost<Account>("/admin/accounts", { handle, password });
export const setAccountActive = (id: number, active: boolean) => apiPatch<Account>(`/admin/accounts/${id}`, { active });
