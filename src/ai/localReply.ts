/**
 * Honest offline preview replies for RUS.
 *
 * These are deterministic fallbacks, not the trained RUS language model.
 * They keep the chat flow testable while the native model runtime is being
 * repaired and the matching model package is published.
 */
export function getPreviewReply(message: string): string {
  const normalized = message
    .toLocaleLowerCase()
    .trim()
    .replace(/[^a-z0-9\\s']/g, " ")
    .replace(/\\s+/g, " ");

  const greeting = /^(hi|hello|hey|hiya|howdy|good morning|good afternoon|good evening)(\\s+(rus|there))?$/.test(normalized);
  if (greeting) {
    return "Hey! I'm RUS. I'm here and ready to chat. My own language model is still being connected, so this is a basic offline preview reply for now.";
  }

  if (/^(thanks|thank you|thx|ty)( rus)?$/.test(normalized)) {
    return "You're welcome! I'm glad you're here. My full language model is still being connected.";
  }

  if (/^(bye|goodbye|see you|later)( rus)?$/.test(normalized)) {
    return "See you later! I'll be here when you come back.";
  }

  if (/^(who are you|what are you|what is rus)\\??$/.test(normalized)) {
    return "I'm RUS, a personal AI project being built around its own language model. The full model isn't connected in this app build yet.";
  }

  if (/^(help|what can you do)\\??$/.test(normalized)) {
    return "I can receive and save your messages, and handle a few basic offline replies. My trained language model still needs to be connected before I can answer general questions properly.";
  }

  return "I received your message and saved it. My trained RUS language model isn't connected in this build yet, so I can't generate a proper answer to that just now. We're keeping RUS independent and aren't routing your message to another AI provider.";
}
