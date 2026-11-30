import {createApi} from '@reduxjs/toolkit/query/react';
import {baseQueryWithReauth} from './baseQueryWithReauth';
import {liveQueryDefaults} from './rtkDefaults';
import {calendarKey, daysBetweenKeys, getSiteTimeZone, wallStamp, zoneOffset} from '../siteTime';


/**
 * Converts a date string with timezone to local timezone
 * @param {string} dateString - Date string in format '2025-06-28T18:04:59+01:00'
 * @param {boolean} convertEoD - If true, converts time to 23:59:00 of the closest day
 * @returns {string} Date string in local timezone without timezone info
 */
export const convertToLocalTimezone = (dateString, convertEoD = false) => {
    if (!dateString) return dateString;
    const d = new Date(dateString);
    if (Number.isNaN(d.getTime())) return dateString;
    const zone = getSiteTimeZone();

    // overwrite timestamp for workout "steps"
    if (convertEoD) {
        const key = calendarKey(d, zone);
        const hour = Number(wallStamp(d, zone).slice(11, 13));
        const day = hour < 12
            ? calendarKey(new Date(d.getTime() - 24 * 60 * 60 * 1000), zone)
            : key;
        return `${day}T23:59:00`;
    }

    return wallStamp(d, zone);
};

/**
 * Adds local timezone offset to a date string that doesn't have timezone info
 * @param {string} dateString - Date string in format '2025-06-28T18:04:59'
 * @returns {string} Date string with local timezone offset
 */
export const addLocalTimezone = (dateString) => {
    if (!dateString) return dateString;
    // The form edits a wall clock in the site zone. Attach that zone's
    // offset, not the phone's, or a UK phone would shift a Zurich time.
    const match = String(dateString).match(/^(\d{4})-(\d{2})-(\d{2})T(\d{2}):(\d{2})(?::(\d{2}))?/);
    if (!match) return dateString;
    const guess = new Date(Date.UTC(
        Number(match[1]), Number(match[2]) - 1, Number(match[3]),
        Number(match[4]), Number(match[5]), Number(match[6] || 0),
    ));
    const zone = getSiteTimeZone();
    let offset = zoneOffset(guess, zone);
    const sign = offset.startsWith("-") ? -1 : 1;
    const minutes = sign * (Number(offset.slice(1, 3)) * 60 + Number(offset.slice(4, 6)));
    offset = zoneOffset(new Date(guess.getTime() - minutes * 60000), zone);
    return `${dateString}${offset}`;
};


export const dateFormatter = (dateString, convertEoD = false) => {
    // Null/empty timestamps (e.g. never-synced providers) get a neutral
    // shape instead of NaN epochs and "Invalid Date" strings.
    if (!dateString) {
        return {epoch: 0, date_iso: "", date_readable: "", time_24h: "", days_ago: null, weeksAgo: null};
    }
    const date = new Date(dateString);
    if (Number.isNaN(date.getTime())) {
        return {epoch: 0, date_iso: "", date_readable: "", time_24h: "", days_ago: null, weeksAgo: null};
    }
    const zone = getSiteTimeZone();
    const wall = convertEoD ? convertToLocalTimezone(dateString, true) : "";
    const dateKey = convertEoD ? wall.slice(0, 10) : calendarKey(date, zone);
    const todayKey = calendarKey(new Date(), zone);
    const daysAgo = daysBetweenKeys(todayKey, dateKey);
    const todayIndex = new Date(`${todayKey}T12:00:00Z`).getUTCDay();
    const back = todayIndex !== 0 ? todayIndex : 7;
    const prevSunday = new Date(`${todayKey}T12:00:00Z`);
    prevSunday.setUTCDate(prevSunday.getUTCDate() - back);
    const prevKey = prevSunday.toISOString().slice(0, 10);
    const weeksAgo = Math.floor(daysBetweenKeys(prevKey, dateKey) / 7) + 1;
    const readableSource = convertEoD ? new Date(`${dateKey}T12:00:00Z`) : date;
    const zoneOpts = {timeZone: convertEoD ? "UTC" : zone};

    return {
        epoch: Math.floor(date.getTime() / 1000),
        date_iso: dateKey,
        date_readable: readableSource.toLocaleDateString('en-US', {
            weekday: 'short',
            month: 'short',
            day: 'numeric',
            ...zoneOpts,
        }),
        time_24h: convertEoD ? wall.slice(11, 16) : readableSource.toLocaleTimeString('en-US', {
            hour: '2-digit',
            minute: '2-digit',
            hour12: false,
            ...zoneOpts,
        }),
        weeksAgo: weeksAgo,
        days_ago: daysAgo,
    };
};


export const workoutsApi = createApi({
    reducerPath: 'workoutsApi',
    baseQuery: baseQueryWithReauth,
    tagTypes: ['Workout'],
    ...liveQueryDefaults,
    endpoints: (builder) => ({
        getWorkouts: builder.query({
            query: (params = {}) => ({
                url: `workout/`, //?${new URLSearchParams(params).toString()}
                method: 'GET',
                params: params,
            }),
            transformResponse: (response) => {
                return response.map(workout => {
                    return {
                        ...workout,
                        start_datetime_fmt: dateFormatter(workout.start_datetime, workout.sport_type === 'Steps'), // format datetime
                        start_datetime: convertToLocalTimezone(workout.start_datetime, workout.sport_type === 'Steps'), // convert to local timezone
                    };
                });
            },
            // providesTags: (result = []) => result.map(({id}) => ({type: 'Workout', id})),
            providesTags: (result = []) => result.length ? [...result.map(({id}) => ({ type: 'Workout', id })), { type: 'Workout' }] : [{ type: 'Workout' }],
        }),
        getWorkoutById: builder.query({
            query: (id) => ({
                url: `workout/${id}/`,
                method: 'GET',
            }),
            transformResponse: (response) => {
                return {
                    ...response,
                    start_datetime_fmt: dateFormatter(response.start_datetime, response.sport_type === 'Steps'),
                    start_datetime: convertToLocalTimezone(response.start_datetime, response.sport_type === 'Steps'),
                };
            },
            providesTags: (result, error, id) => [{type: 'Workout', id}],
        }),
        // Server-side aggregates for the dashboard. The list endpoint
        // caps at 100 rows, so lifetime counts / 30-day stats / streak
        // must come from here - computing them from the loaded page
        // silently under-reported active users.
        getWorkoutSummary: builder.query({
            query: () => ({
                url: `workout/summary/`,
                method: 'GET',
            }),
            providesTags: ['Workout'],
        }),
        addWorkout: builder.mutation({
            query: (newWorkout) => ({
                url: 'workout/',
                method: 'POST',
                body: {
                    ...newWorkout,
                    start_datetime: addLocalTimezone(newWorkout.start_datetime), // add timezone
                },
            }),
            invalidatesTags: ['Workout'],
        }),
        updateWorkout: builder.mutation({
            query: ({id, ...patch}) => ({
                url: `workout/${id}/`,
                method: 'PATCH',
                body: {
                    ...patch,
                    // Only modify start_datetime if it exists in the patch
                    ...(patch.start_datetime && {
                        start_datetime: addLocalTimezone(patch.start_datetime) // add timezone
                    }),
                },
            }),
            invalidatesTags: (result, error, {id}) => [{type: 'Workout', id}, 'Workout'],
        }),
        deleteWorkout: builder.mutation({
            query: (id) => ({
                url: `workout/${id}/`,
                method: 'DELETE',
            }),
            invalidatesTags: (result, error, id) => [{type: 'Workout', id}, 'Workout'],
        }),
    }),
});

export const {
    useGetWorkoutsQuery,
    useGetWorkoutByIdQuery,
    useGetWorkoutSummaryQuery,
    useAddWorkoutMutation,
    useUpdateWorkoutMutation,
    useDeleteWorkoutMutation,
} = workoutsApi;