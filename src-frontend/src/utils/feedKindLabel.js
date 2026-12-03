/** Labels for feed chips. Retired features stay readable as a note. */

const LABELS = {
    activity: "Workout",
    push: "Ping",
    nudge: "Nudge",
    photo: "Photo",
    test: "Preview",
    handover: "Handover",
    echo: "Echo",
    claim: "Claimed",
    war: "War",
    skiweek: "Ski week",
    meter: "Après meter",
    briefing: "Briefing",
};

const RETIRED = {
    order: "Note",
    duel: "Note",
    sigh: "Note",
    dunce: "Note",
};

export function feedKindLabel(kind, fallback = "Coach") {
    if (RETIRED[kind]) return RETIRED[kind];
    return LABELS[kind] || fallback;
}
