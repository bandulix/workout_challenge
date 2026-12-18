import React, {useMemo} from "react";
import {useLocation} from "react-router-dom";
import {isPublicPath} from "../utils/publicPath";
import {backdropUrls} from "../utils/dailyBackdrop";

// Authenticated app pages sit on the clean flat #0b0b0c dark canvas from
// docs/design-brief.md so cards and typography stay crisp without background
// photo noise. Public/auth/force-update screens keep the subtle atmospheric
// photo plate.
export default function AppBackdrop({forceCinematic = false}) {
    const {pathname} = useLocation();
    const cinematic = forceCinematic || isPublicPath(pathname);
    const urls = useMemo(() => (cinematic ? backdropUrls() : null), [cinematic]);

    if (!cinematic) {
        return (
            <div className="app-backdrop app-backdrop--canvas" aria-hidden="true">
                <div className="app-backdrop-veil absolute inset-0"/>
            </div>
        );
    }

    return (
        <div className="app-backdrop app-backdrop--cinematic" aria-hidden="true">
            <picture>
                <source srcSet={urls.webp} type="image/webp"/>
                <img src={urls.jpg} alt="" className="app-backdrop-img animate-kenburns"/>
            </picture>
            <div className="app-backdrop-veil absolute inset-0 bg-gradient-to-b from-ink-950/35 via-ink-950/55 to-ink-950/92"/>
        </div>
    );
}
