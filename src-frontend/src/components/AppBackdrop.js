import React, {useMemo} from "react";
import {useLocation} from "react-router-dom";
import {isPublicPath} from "../utils/publicPath";
import {backdropUrls} from "../utils/dailyBackdrop";

// One action plate behind the whole app, swapped once a local calendar
// day. Slow Ken Burns zoom runs on every screen. Coach gets a quieter
// veil so the persona hero wash can lead without fighting the plate.
export default function AppBackdrop({forceCinematic = false}) {
    const {pathname} = useLocation();
    const cinematic = forceCinematic || isPublicPath(pathname);
    const onCoach = pathname === "/coach" || pathname.startsWith("/coach/");
    const {webp, jpg} = useMemo(() => backdropUrls(), []);

    const veil = cinematic
        ? "bg-gradient-to-b from-ink-950/35 via-ink-950/55 to-ink-950/92"
        : onCoach
            ? "bg-gradient-to-b from-ink-950/78 via-ink-950/86 to-ink-950/96"
            : "bg-gradient-to-b from-ink-950/74 via-ink-950/84 to-ink-950/95";

    const imgOpacity = cinematic ? "" : onCoach ? " opacity-35" : " opacity-45";

    return (
        <div className="app-backdrop" aria-hidden="true">
            <picture>
                <source srcSet={webp} type="image/webp"/>
                <img src={jpg} alt="" className={"app-backdrop-img animate-kenburns" + imgOpacity}/>
            </picture>
            <div className={"app-backdrop-veil absolute inset-0 " + veil}/>
        </div>
    );
}
