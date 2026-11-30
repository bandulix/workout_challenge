import React, {useEffect, useMemo, useState} from "react";
import {
    useAddDrillConfigMutation,
    useDeleteDrillConfigMutation,
    useGetDrillConfigsQuery,
    useGetPersonasQuery,
    useRunTestMessageMutation,
    useUpdateDrillConfigMutation,
} from "../utils/reducers/drillInstructorSlice";
import {BeatLoader} from "react-spinners";
import {FIELD_INPUT_CLASS, Modal, SaveButton, useFormDirty} from "./basicComponents";
import PersonaAvatar from "../components/PersonaAvatar";
import {confirmAction, notice} from "../utils/dialogs";
import {toast} from "../utils/toasts";
import {errText} from "../utils/errors";
import {getSiteTimeZone} from "../utils/siteTime";
import {clearBodyScrollLock} from "../utils/overlay";
import {PersonaEditModal} from "./drillInstructorPersonaModal";
import {
    useGetChallengeReadinessQuery,
    useUpdateChallengeReadinessMutation,
} from "../utils/reducers/readinessSlice";

const PLACEHOLDER_BODY = "Your coach standing by. Drop a workout to see me in action.";


function SettingsGroup({title, hint, children}) {
    return (
        <section className="rounded-2xl glass-inset p-4 space-y-3">
            <div>
                <h3 className="font-display text-xs uppercase tracking-[0.16em]">{title}</h3>
                {hint && <p className="mt-1 text-xs text-gray-500 dark:text-gray-400">{hint}</p>}
            </div>
            {children}
        </section>
    );
}

function ToggleRow({on, onChange, label, hint, error}) {
    return (
        <button type="button" role="switch" aria-checked={on} onClick={() => onChange(!on)}
                className="w-full text-left rounded-2xl glass-card px-3.5 py-3 flex items-start gap-3 transition active:scale-[0.99]">
            <div className="min-w-0 flex-1">
                <p className="text-sm font-semibold text-ink-950 dark:text-gray-100">{label}</p>
                {hint && <p className="mt-0.5 text-xs text-gray-500 dark:text-gray-400 leading-relaxed">{hint}</p>}
                {error && <p className="mt-1 text-xs text-red-500">{error}</p>}
            </div>
            <span aria-hidden="true"
                  className={"mt-0.5 shrink-0 h-6 w-11 rounded-full p-0.5 transition " +
                      (on ? "bg-volt-400 shadow-glow-volt" : "bg-ink-950/15 dark:bg-ink-700")}>
                <span className={"block h-5 w-5 rounded-full bg-white shadow transition-transform " +
                    (on ? "translate-x-5" : "translate-x-0")}/>
            </span>
        </button>
    );
}


function ListenBonusToggle({competitionId}) {
    const {data, isError} = useGetChallengeReadinessQuery(competitionId, {skip: !competitionId});
    const [updateSetting] = useUpdateChallengeReadinessMutation();
    if (isError || !data) return null;
    return (
        <SettingsGroup title="Listened to the coach"
                       hint="Off by default. Recovery sessions already earn points under the normal rules. This adds a small extra only when someone does their personal order.">
            <ToggleRow
                on={!!data.listen_bonus_enabled}
                onChange={(on) => updateSetting({competitionId, body: {listen_bonus_enabled: on}})}
                label="Small bonus for doing the order"
                hint={data.listen_bonus_enabled
                    ? `${data.listen_bonus_points} points, once, on top of the usual score.`
                    : "Leave this off and the board stays exactly as it is."}
            />
        </SettingsGroup>
    );
}


export default function DrillInstructorConfigForm({competition, setModalState}) {
    const {data: personas, isLoading: personasLoading, refetch: refetchPersonas} = useGetPersonasQuery();
    const {data: configs, isLoading: configsLoading, refetch: refetchConfigs} = useGetDrillConfigsQuery();
    const [addDrillConfig, {isLoading: addLoading, error: addError}] = useAddDrillConfigMutation();
    const [updateDrillConfig, {isLoading: updateLoading, error: updateError}] = useUpdateDrillConfigMutation();
    const [deleteDrillConfig, {isLoading: deleteLoading}] = useDeleteDrillConfigMutation();
    const [runTestMessage, {isLoading: testLoading, error: testError}] = useRunTestMessageMutation();

    const existing = useMemo(
        () => (configs || []).find((cfg) => cfg.competition === competition.id) || null,
        [configs, competition.id],
    );

    // Activate already meant "turn it on" - default checked for a new
    // config so the owner is not asked twice, then left with a benched coach.
    const [enabled, setEnabled] = useState(true);
    const [persona, setPersona] = useState("");
    const [showPersonaEditor, setShowPersonaEditor] = useState(false);
    const [sendPushOnChanges, setSendPushOnChanges] = useState(false);
    const [testBody, setTestBody] = useState(PLACEHOLDER_BODY);
    const [fieldErrors, setFieldErrors] = useState({});
    const [formError, setFormError] = useState("");

    const [initialSnapshot, setInitialSnapshot] = useState(null);
    useEffect(() => {
        if (existing) {
            setEnabled(!!existing.enabled);
            setPersona(existing.persona ?? "");
            setSendPushOnChanges(!!existing.send_push_on_activity);
            setInitialSnapshot({
                enabled: !!existing.enabled,
                persona: existing.persona ?? "",
                sendPushOnChanges: !!existing.send_push_on_activity,
            });
        }
    }, [existing]);

    useEffect(() => {
        if (addError) setFormError(errText(addError, "Could not create the coach. Please try again."));
        if (updateError) setFormError(errText(updateError, "Could not save the coach. Please try again."));
    }, [addError, updateError]);

    async function handleSubmit() {
        setFieldErrors({});
        setFormError("");
        const payload = {
            competition: competition.id,
            enabled,
            persona,
            // Per-workout reactions are the coach, not optional chatter.
            // Nudges and random pep talks stay retired.
            comment_on_activity: true,
            nudge_on_inactivity: false,
            random_push: false,
            send_push_on_activity: sendPushOnChanges,
        };

        try {
            if (existing) {
                await updateDrillConfig({id: existing.id, body: payload}).unwrap();
            } else {
                await addDrillConfig(payload).unwrap();
            }
            await refetchConfigs();
            setModalState(false);
            clearBodyScrollLock();
            toast.success(existing ? "Saved." : "Coach created.");
        } catch (err) {
            console.error("Config save failed", err);
            setFieldErrors(err?.data || {});
            // A failed save must be unmistakable - e.g. enabling without
            // picking a persona only showed a small inline error before,
            // which read as "the app forgot my activation".
            await notice(errText(err, "Could not save the coach. Pick a persona and try again."));
        }
    }

    async function handleDelete() {
        if (!existing) return;
        const confirmation = await confirmAction("Remove the coach from this challenge?");
        if (!confirmation) return;
        try {
            await deleteDrillConfig(existing.id).unwrap();
            await refetchConfigs();
            setModalState(false);
            clearBodyScrollLock();
        } catch (err) {
            await notice(errText(err, "Could not remove the coach. Please try again."));
        }
    }

    async function handleTest() {
        if (!existing) {
            await notice("Save the configuration first before sending a test message.");
            return;
        }
        try {
            const res = await runTestMessage({config_id: existing.id, body: testBody || PLACEHOLDER_BODY}).unwrap();
            if (res?.error) {
                await notice("The coach could not save the test message: " + res.error);
            } else {
                await notice("Test message saved to the audit log (id " + (res?.id || "n/a") + ").");
            }
        } catch (err) {
            await notice(errText(err, "Failed to run the test message. Please try again."));
        }
    }

    const personasList = personas || [];

    return (
        <Modal title="Coach" landscape={true} setShowModal={setModalState}
               isLoading={configsLoading || personasLoading || addLoading || updateLoading || deleteLoading}
               confirmDiscard={useFormDirty(
                   {enabled, persona, sendPushOnChanges},
                   initialSnapshot,
               )}>
            <SettingsGroup title="On duty"
                           hint="Pick the starting coach. Everyone in the challenge can vote for next week's instructor — the winner takes over each Monday. An on-duty coach comments on every logged workout.">
                <ToggleRow
                    on={enabled}
                    onChange={setEnabled}
                    label="Activate the coach for this challenge"
                    hint={enabled ? "On duty — every logged workout gets a coach reaction, and a photo gets an edited picture." : "Benched — automatic coach posts are paused."}
                    error={fieldErrors.enabled}
                />
                {existing && (
                    <p className="text-[11px] text-gray-500 dark:text-gray-400 px-0.5">
                        {existing.messages_posted ?? 0} {(existing.messages_posted === 1) ? "message" : "messages"} posted
                        {existing.last_posted_at && <> · last {new Date(existing.last_posted_at).toLocaleString(undefined, {timeZone: getSiteTimeZone()})}</>}
                    </p>
                )}
                {existing?.last_error && (
                    <p className="text-xs text-red-500">Last error: {existing.last_error}</p>
                )}
            </SettingsGroup>

            <SettingsGroup title="Starting coach" hint="Built-ins, coaches you made, and any a teammate released for others to use.">
                {fieldErrors.persona && (
                    <p className="text-xs text-red-500" role="alert">Coach: {String(fieldErrors.persona)}</p>
                )}
                <div className="grid grid-cols-2 sm:grid-cols-3 gap-2">
                    {personasList.map((p) => {
                        const selected = String(persona) === String(p.id);
                        return (
                            <button key={p.id} type="button" onClick={() => setPersona(p.id)}
                                    aria-label={p.name}
                                    aria-pressed={selected}
                                    className={"flex flex-col items-center gap-2 rounded-2xl p-3 text-center transition active:scale-[0.97] " +
                                        (selected
                                            ? "bg-volt-400/15 dark:bg-volt-400/10 shadow-glow-volt ring-1 ring-volt-500"
                                            : "glass-card hover:ring-1 hover:ring-volt-500/50")}>
                                <PersonaAvatar persona={p} size={56} glow={selected}/>
                                <div className="min-w-0 w-full">
                                    <p className="text-sm font-bold leading-tight truncate">{p.name}</p>
                                    <p className="text-[11px] text-gray-500 dark:text-gray-400 italic leading-tight mt-0.5 line-clamp-2">
                                        {p.tagline || p.description}
                                    </p>
                                    {p.mine && (
                                        <p className="text-[10px] font-bold uppercase tracking-wide text-muted mt-1">Yours</p>
                                    )}
                                    {!p.mine && p.is_shared && (
                                        <p className="text-[10px] font-bold uppercase tracking-wide text-gray-500 mt-1">
                                            From {p.created_by_name || "a teammate"}
                                        </p>
                                    )}
                                </div>
                            </button>
                        );
                    })}
                </div>
                {personasList.length === 0 && (
                    /* Dead end no more: creating a coach from here keeps the
                       activation flow alive. */
                    <div className="rounded-2xl glass-well p-4 text-center">
                        <p className="text-sm text-gray-500 dark:text-gray-400">No coaches yet.</p>
                        <button type="button" onClick={() => setShowPersonaEditor(true)}
                                className="mt-2 inline-flex min-h-[44px] items-center btn-plate px-4 py-2 text-xs font-bold transition">
                            Create your coach
                        </button>
                    </div>
                )}
            </SettingsGroup>

            <SettingsGroup title="Event notifications"
                           hint="Comments on every workout stay on while the coach is on duty. Random pep talks and inactivity nudges stay off.">
                <ToggleRow
                    on={sendPushOnChanges}
                    onChange={setSendPushOnChanges}
                    label="Browser push on standings and Echo changes"
                    hint="Includes standings/Echo changes and personal replies to posts. People opt in from Home."
                    error={fieldErrors.send_push_on_activity}
                />
            </SettingsGroup>

            <ListenBonusToggle competitionId={competition?.id}/>

            {existing && (
                <SettingsGroup title="Preview a test message"
                               hint="Saved to the audit log so you can hear exactly how this coach would talk.">
                    <div className="flex flex-wrap gap-2 items-center">
                        <input
                            type="text"
                            className={FIELD_INPUT_CLASS + " flex-1 min-w-[12rem]"}
                            value={testBody}
                            onChange={(e) => setTestBody(e.target.value)}
                            aria-label="Test message"
                        />
                        <button type="button" onClick={handleTest} disabled={testLoading}
                                className="shrink-0 min-h-[44px] px-5 btn-plate text-sm font-bold transition disabled:opacity-50 disabled:shadow-none">
                            {testLoading ? <BeatLoader size={6} color="#0b0b0c"/> : "Send"}
                        </button>
                    </div>
                    {testError && (
                        <p className="text-xs text-red-500 italic">
                            {errText(testError, "The test message failed. Please try again.")}
                        </p>
                    )}
                </SettingsGroup>
            )}

            {formError && <p className="text-center text-danger-text text-xs italic">{formError}</p>}

            <div className="flex flex-col-reverse sm:flex-row sm:items-center sm:justify-between gap-3 pt-1">
                {existing ? (
                    <button type="button" onClick={handleDelete}
                            className="text-sm font-semibold text-red-500 dark:text-red-400 hover:underline px-1 min-h-[44px]">
                        Remove coach
                    </button>
                ) : (
                    <span/>
                )}
                <SaveButton onClick={handleSubmit} label={existing ? "Save" : "Activate"} highlighted={true} larger={true}/>
            </div>
            {showPersonaEditor && (
                <PersonaEditModal persona={{}} setModalState={(open) => {
                    if (open === false) {
                        setShowPersonaEditor(false);
                        refetchPersonas();
                    }
                }}/>
            )}
        </Modal>
    );
}
