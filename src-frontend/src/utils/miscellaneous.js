import React from "react";
import {AlertCircle} from "lucide-react";
import {useDispatch} from "react-redux";
import {useLocation} from "react-router-dom";
import {isPublicPath} from "./publicPath";


function throwErrorWithCode(message, errorCode) {
    const error = new Error(message);
    error.code = errorCode;
    error.status = errorCode;
    error.statusText = message;
    error.ok = false;
    throw error;
}


function deepDiff(obj1, obj2) {
    const diff = {};
    const keys = new Set([...Object.keys(obj1), ...Object.keys(obj2)]);
    keys.forEach(key => {
        const val1 = obj1[key];
        const val2 = obj2[key];

        if (typeof val1 === 'object' && val1 && typeof val2 === 'object' && val2) {
            const nested = deepDiff(val1, val2);
            if (Object.keys(nested).length > 0) diff[key] = nested;
        } else if (val1 !== val2) {
            diff[key] = {from: val1, to: val2};
        }
    });
    return diff;
}

function compareDictLists(oldDict, newDict) {
    const oldMap = Object.fromEntries(oldDict.map(item => [item.id, item]));
    const newMap = Object.fromEntries(newDict.filter(i => i.id).map(item => [item.id, item]));

    const newEntries = newDict.filter(item => !item.id);

    const deletedEntries = oldDict.filter(item => !newMap[item.id]);

    const changedEntries = [];
    for (const id in newMap) {
        if (oldMap[id]) {
            const diff = deepDiff(oldMap[id], newMap[id]);
            if (Object.keys(diff).length > 0) {
                changedEntries.push({id, index: oldMap[id]?.index, changes: diff});
            }
        }
    }

    return {newEntries, deletedEntries, changedEntries};
}


function BoxSection({additionalClasses = '', children}) {
    return (
        <div className={"glass-card rounded-3xl p-5 sm:p-6 " + additionalClasses}>
            {children}
        </div>
    )
}


function ErrorBoxSection({errorMsg, additionalClasses = ''}) {
    const dispatch = useDispatch();

    function handleReload() {
        dispatch({type: 'RESET_STORE'});
        window.location.reload();
    }

    return (
        <BoxSection additionalClasses={"flex items-center justify-center " + additionalClasses}>
            <div className="flex flex-col items-center text-center gap-3 max-w-md px-2 py-2">
                <AlertCircle className="w-12 h-12 text-red-500"/>
                <p className="font-display text-lg uppercase tracking-wide">That didn't work</p>
                <p className="text-sm text-gray-600 dark:text-gray-400">
                    Reload usually fixes it. If it keeps happening, log out and back in.
                </p>
                <button type="button" onClick={handleReload}
                        className="px-5 py-2.5 btn-plate text-sm font-bold transition">
                    Reset & reload
                </button>
                <a href="/logout" className="text-sm font-semibold  text-ink-950 dark:text-white underline">Log out</a>
                {errorMsg && (
                    <details className="w-full text-left">
                        <summary className="cursor-pointer text-xs text-gray-500 dark:text-gray-400">Technical details</summary>
                        <p className="mt-1 text-xs text-gray-400 font-mono break-all">{errorMsg}</p>
                    </details>
                )}
            </div>
        </BoxSection>
    )
}

// Top-level error boundary: without one, any render-time exception (e.g.
// unexpected API data) unmounts the entire React tree and leaves the user
// staring at a white screen with no way out. The fallback offers a reload
// button so the user can recover directly - no need to know how to kill
// and restart the PWA.
class ErrorBoundary extends React.Component {
    constructor(props) {
        super(props);
        this.state = {hasError: false};
    }

    static getDerivedStateFromError() {
        return {hasError: true};
    }

    componentDidCatch(error, info) {
        console.error('Unhandled UI error caught by the error boundary:', error, info);
    }

    render() {
        if (!this.state.hasError) return this.props.children;

        return (
            <div className="min-h-screen flex items-center justify-center p-6">
                <div className="glass-card rounded-3xl p-8 max-w-md w-full text-center space-y-4">
                    <AlertCircle className="w-12 h-12 mx-auto text-red-500"/>
                    <p className="font-display text-lg uppercase tracking-wide dark:text-white">Something went wrong</p>
                    <p className="text-sm text-gray-600 dark:text-gray-400">
                        The app hit an unexpected error. Reloading usually fixes it.
                    </p>
                    <button
                        onClick={() => window.location.reload()}
                        className="w-full px-5 py-3 btn-plate font-bold text-sm transition">
                        Reload the app
                    </button>
                    <p className="text-xs text-gray-500 dark:text-gray-400">
                        If the problem keeps coming back, <a href="/logout" className=" text-ink-950 dark:text-white underline">log out</a> and
                        log back in. If it still persists, contact the administrator.
                    </p>
                </div>
            </div>
        );
    }
}


function PageWrapper({additionClasses = '', children}) {
    // The floating dock (bar + raised coach lens + its own safe-area
    // inset) covers the bottom of the scroll. Phone padding is the nav
    // height plus the safe area so the last card clears it. At md+ the
    // nav is a left
    // rail, so bottom padding collapses and content shifts right of
    // the rail (md:pl-[112px]) - but only off public pages.
    const isPublic = isPublicPath(useLocation().pathname);
    const chrome = isPublic ? " is-public" : "";
    // When the verify-email banner is visible, html.wc-verify-banner +
    // .wc-page-wrap (see index.css) clears the fixed overlay.
    // Bottom and left insets live in index.css so the foldable rail and
    // the phone dock share one breakpoint.
    return (
        <div className={"wc-page-wrap relative z-10 min-h-screen text-ink-950 dark:text-white p-2 sm:p-6 " + chrome + additionClasses}>
            <div className="pointer-events-none absolute inset-x-0 top-0 h-36 bg-gradient-to-b from-[#efece4]/30 to-transparent dark:from-volt-400/5" aria-hidden="true"/>
            {children}
        </div>
    )
}

// One broken card, feed post, or payload must not unmount the page.
// The root ErrorBoundary replaces the whole app; this one replaces
// only the subtree that threw.
class Isolate extends React.Component {
    constructor(props) {
        super(props);
        this.state = {failed: false};
    }

    static getDerivedStateFromError() {
        return {failed: true};
    }

    componentDidCatch(error) {
        console.error("Skipped a broken section:", error);
    }

    render() {
        if (!this.state.failed) return this.props.children;
        if ("fallback" in this.props) return this.props.fallback;
        return <p className="px-1 py-2 text-sm text-muted">This part couldn&apos;t be shown.</p>;
    }
}

export {throwErrorWithCode, deepDiff, compareDictLists, PageWrapper, BoxSection, ErrorBoxSection, ErrorBoundary, Isolate};