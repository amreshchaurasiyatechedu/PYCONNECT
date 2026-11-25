import { create } from "zustand";

export const useAuthStore = create((set) => ({
  accessToken: null,
  profile: null,
  ready: false,
  setAccessToken: (accessToken) => set({ accessToken }),
  setProfile: (profile) => set({ profile }),
  clearSession: () => set({ accessToken: null, profile: null }),
  setReady: (ready) => set({ ready }),
}));
