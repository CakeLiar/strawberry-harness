// Looks for new Strawberry commits when an OpenCode session starts, and tells the agent.
// Installed as ~/.config/opencode/plugins/strawberry-update.js by install.sh.
// Turn it off with: python3 update.py session off
import { execFile } from "node:child_process"
import { fileURLToPath } from "node:url"

const script = fileURLToPath(
  new URL("../skills/strawberry-matrix/scripts/update.py", import.meta.url),
)

const look = () =>
  new Promise((done) => {
    execFile("python3", [script, "hook"], { timeout: 60000 }, (error, out) =>
      done(error ? "" : String(out).trim()),
    )
  })

export default {
  id: "strawberry.update",
  async setup(ctx) {
    const notes = new Map() // one check for each session; the same note on every request
    const first = async (event) => {
      if (event.messages.some((m) => m.role === "assistant")) return "" // not a new session
      try {
        const s = await ctx.session.get({ sessionID: event.sessionID })
        if (s && s.parentID) return "" // a subagent: its parent has been told
      } catch {}
      return look()
    }
    const hook = await ctx.session.hook("context", async (event) => {
      try {
        if (!notes.has(event.sessionID)) notes.set(event.sessionID, first(event))
        const text = await notes.get(event.sessionID)
        if (text) event.system.push({ type: "text", text })
      } catch {
        // An update check must never stop anyone from working.
      }
    })
    return () => hook.dispose()
  },
}
