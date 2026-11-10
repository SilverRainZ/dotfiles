/**
 * Desktop notification with session name.
 *
 * Sends a notify-send notification when the agent settles and waits for
 * input. Title is the session name (falling back to the project directory
 * name), body is a snippet of the last assistant reply.
 */

import { spawn } from "node:child_process";
import { basename } from "node:path";
import type { ExtensionAPI } from "@earendil-works/pi-coding-agent";

const MAX_BODY = 200;

function lastAssistantText(messages: Array<{ role?: string; content?: unknown }>): string {
	for (let i = messages.length - 1; i >= 0; i--) {
		const message = messages[i];
		if (message?.role !== "assistant") continue;
		const content = message.content;
		const text =
			typeof content === "string"
				? content
				: Array.isArray(content)
					? content
							.filter((p) => p && typeof p === "object" && (p as { type?: string }).type === "text")
							.map((p) => (p as { text: string }).text)
							.join("\n")
					: "";
		const cleaned = text.replace(/\s+/g, " ").trim();
		if (cleaned) return cleaned;
	}
	return "";
}

export default function (pi: ExtensionAPI) {
	pi.on("agent_end", async (event, ctx) => {
		const sessionName = pi.getSessionName() || basename(ctx.cwd) || "pi";
		const snippet = lastAssistantText(event.messages ?? []);
		const body = snippet.length > MAX_BODY ? `${snippet.slice(0, MAX_BODY - 1)}…` : snippet;
		spawn("notify-send", ["--app-name=pi", sessionName, body || "Ready for input"], {
			detached: true,
			stdio: "ignore",
		}).unref();
	});
}
