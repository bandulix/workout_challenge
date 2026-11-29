const CHARACTER_COUNT_SUFFIX_RE = /\s*\(\s*\d+\s*(?:zeichen|characters?|chars?)\s*\)([.!?])?\s*$/i;

export function stripCharacterCountSuffix(text) {
    if (typeof text !== "string" || !text) return text;
    return text.replace(CHARACTER_COUNT_SUFFIX_RE, "$1").trim();
}

// Feed copy. A missing or non-string body must stay an empty string:
// callers chain `.replace` / `.trim`, and one null coach line used to
// throw and take the whole challenge page down with it.
export function displayCoachText(text) {
    const stripped = stripCharacterCountSuffix(typeof text === "string" ? text : "");
    return String(stripped || "").replace(/\u200b/g, "");
}
