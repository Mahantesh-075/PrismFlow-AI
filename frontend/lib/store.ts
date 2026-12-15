import { create } from "zustand";
import type { Asset } from "./api";

type StudioState = {
  asset: Asset | null;
  template: string;
  prompt: string;
  smart: boolean;
  mode: string;
  color: string;
  title: string;
  seed: string;
  save: (asset: Asset | null) => void;
  setTemplate: (template: string) => void;
  setPrompt: (prompt: string) => void;
  toggleSmart: (smart: boolean) => void;
  setMode: (mode: string) => void;
  setColor: (color: string) => void;
  setTitle: (title: string) => void;
  setSeed: (seed: string) => void;
  loadIntoStudio: (asset: Asset) => void;
};

export const useStudio = create<StudioState>((set) => ({
  asset: null,
  template: "youtube_thumbnail",
  prompt:
    "A luminous sun above layered mountain ridges, reflected in a still lake at dusk",
  smart: true,
  mode: "draft",
  color: "",
  title: "",
  seed: "26",
  save: (asset) => set({ asset }),
  setTemplate: (template) => set({ template }),
  setPrompt: (prompt) => set({ prompt }),
  toggleSmart: (smart) => set({ smart }),
  setMode: (mode) => set({ mode }),
  setColor: (color) => set({ color }),
  setTitle: (title) => set({ title }),
  setSeed: (seed) => set({ seed }),
  loadIntoStudio: (a) =>
    set({
      asset: a,
      template: a.template_id,
      prompt: a.prompt,
      smart: a.smart_enhance,
      seed: String(a.seed),
      title: a.title_text,
      color: a.color_palette,
      mode: a.tier === 3 ? "master" : a.tier === 2 ? "standard" : "draft",
    }),
}));
