import { homedir } from "node:os";
import { join } from "node:path";
import { pathToFileURL } from "node:url";
import type { ExtensionFactory } from "@earendil-works/pi-coding-agent";

export function loadPatchedExtension(relativePath: string): ExtensionFactory {
  return async (pi) => {
    const path = join(homedir(), "git", "pi-patches-1.6", relativePath);
    const extension: { default: ExtensionFactory } = await import(pathToFileURL(path).href);
    await extension.default(pi);
  };
}
