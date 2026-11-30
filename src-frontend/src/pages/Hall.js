import {useEffect, useState} from "react";
import {useSearchParams} from "react-router-dom";
import {PageWrapper} from "../utils/miscellaneous";
import {useProtectedImage} from "../utils/protectedMedia";
import {useGetHallArchiveQuery, useLazyGetHallPhotosQuery} from "../utils/reducers/competitionsSlice";
import {groupHallPhotos} from "../utils/hallGroups";

function HallThumb({photo, onOpen}) {
    const {src} = useProtectedImage(photo.url, "card");
    return (
        <button type="button" onClick={onOpen} className="block min-h-[44px] overflow-hidden rounded-2xl bg-ink-900"
                aria-label={`${photo.label || "Photo"} from ${photo.competition_name || "a challenge"}`}>
            {src ? <img src={src} alt="" className="h-28 w-full object-cover"/> : <span className="block h-28"/>}
        </button>
    );
}

function FullPhoto({photo, onClose}) {
    const {src} = useProtectedImage(photo.url);
    return (
        <div className="fixed inset-0 z-[80] flex items-center justify-center bg-black/90 p-4" role="dialog"
             aria-label={photo.label || "Photo"}>
            <button type="button" onClick={onClose}
                    className="absolute right-4 top-4 min-h-[44px] rounded-full bg-white/10 px-4 text-sm font-bold text-white">
                Close
            </button>
            {src ? <img src={src} alt={photo.caption || photo.label || ""} className="max-h-full max-w-full object-contain"/> : null}
        </div>
    );
}

export default function HallPage() {
    const [params] = useSearchParams();
    const focus = params.get("challenge") || "";
    const {data: archive, isLoading: archiveLoading} = useGetHallArchiveQuery();
    const [load] = useLazyGetHallPhotosQuery();
    const [photos, setPhotos] = useState([]);
    const [next, setNext] = useState(null);
    const [open, setOpen] = useState(null);

    useEffect(() => {
        let cancel = false;
        load({offset: 0, competition: focus || undefined}).unwrap().then((page) => {
            if (cancel) return;
            setPhotos(page.results || []);
            setNext(page.next_offset);
        }).catch(() => {
            if (!cancel) setPhotos([]);
        });
        return () => { cancel = true; };
    }, [focus, load]);

    async function more() {
        if (next == null) return;
        const page = await load({offset: next, competition: focus || undefined}).unwrap();
        setPhotos((current) => [...current, ...(page.results || [])]);
        setNext(page.next_offset);
    }

    const challenges = archive?.challenges || [];
    const groups = groupHallPhotos(photos);
    return (
        <PageWrapper>
            <div className="container mx-auto max-w-3xl p-4 pb-28">
                <h1 className="font-display text-2xl">Hall of Roasts</h1>
                <p className="mt-1 text-sm text-muted">Finished challenges, and every picture from challenges you joined.</p>
                <section className="mt-6" aria-label="Archived challenges">
                    {archiveLoading ? <p className="text-sm text-muted">Loading challenges…</p> : null}
                    {!archiveLoading && challenges.length === 0 ? (
                        <p className="text-sm text-muted">No finished challenges yet.</p>
                    ) : (
                        <ul className="space-y-3">
                            {challenges.map((challenge) => (
                                <li key={challenge.id} id={`hall-challenge-${challenge.id}`}
                                    className={"rounded-3xl glass-card p-4 " + (String(challenge.id) === String(focus) ? "ring-2 ring-volt-400" : "")}>
                                    <p className="font-semibold">{challenge.name}</p>
                                    <p className="text-xs text-muted">{challenge.start_date_fmt} – {challenge.end_date_fmt}</p>
                                    {challenge.winner ? (
                                        <p className="mt-2 text-sm">Winner · {challenge.winner.username} · {Math.round(challenge.winner.points || 0)} pts</p>
                                    ) : (
                                        <p className="mt-2 text-sm text-muted">No scored winner.</p>
                                    )}
                                    {(challenge.standings || []).length > 0 && (
                                        <ol className="mt-2 space-y-1 text-sm">
                                            {challenge.standings.map((row) => (
                                                <li key={row.id}>{row.rank}. {row.username} · {Math.round(row.points || 0)}</li>
                                            ))}
                                        </ol>
                                    )}
                                    <p className="mt-1 text-xs text-muted">{challenge.roast_count} coach {challenge.roast_count === 1 ? "edit" : "edits"}</p>
                                </li>
                            ))}
                        </ul>
                    )}
                </section>
                <section className="mt-8" aria-label="Pictures">
                    {groups.length === 0 ? <p className="text-sm text-muted">No pictures yet.</p> : groups.map((group) => (
                        <div key={group.id} className="mb-6">
                            <h2 className="mb-2 text-sm font-bold">{group.name}</h2>
                            <div className="grid grid-cols-3 gap-2">
                                {group.photos.map((photo) => (
                                    <HallThumb key={`${photo.kind}-${photo.id}`} photo={photo} onOpen={() => setOpen(photo)}/>
                                ))}
                            </div>
                        </div>
                    ))}
                    {next != null && (
                        <button type="button" onClick={more} className="min-h-[44px] w-full btn-plate text-sm font-bold">
                            Load more
                        </button>
                    )}
                </section>
            </div>
            {open ? <FullPhoto photo={open} onClose={() => setOpen(null)}/> : null}
        </PageWrapper>
    );
}
