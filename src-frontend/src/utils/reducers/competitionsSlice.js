import {createApi} from '@reduxjs/toolkit/query/react';
import {baseQueryWithReauth} from './baseQueryWithReauth';
import {liveQueryDefaults} from './rtkDefaults';

export const competitionsApi = createApi({
    reducerPath: 'competitionsApi',
    baseQuery: baseQueryWithReauth,
    tagTypes: ['Competition'],
    ...liveQueryDefaults,
    endpoints: (builder) => ({
        getCompetitions: builder.query({
            query: (params = {}) => ({
                url: `competition/`, //?${new URLSearchParams(params).toString()}
                method: 'GET',
                params: params,
            }),
            providesTags: (result = []) => result.length ? [...result.map(({id}) => ({ type: 'Competition', id })), { type: 'Competition' }] : [{ type: 'Competition' }],
        }),
        getCompetitionById: builder.query({
            query: (id) => ({
                url: `competition/${id}/`,
                method: 'GET',
            }),
            providesTags: (result, error, id) => [{type: 'Competition', id}],
        }),
        getExpeditionByCompetition: builder.query({
            query: (id) => ({
                url: `competition/${id}/expedition/`,
                method: 'GET',
            }),
            providesTags: (result, error, id) => [{type: 'Competition', id}],
        }),
        getSquadBoost: builder.query({
            query: (id) => ({
                url: `competition/${id}/squad-boost/`,
                method: 'GET',
            }),
            providesTags: (result, error, id) => [{type: 'Competition', id}],
        }),
        launchSquadBoost: builder.mutation({
            query: ({id, ...body}) => ({
                url: `competition/${id}/squad-boost/`,
                method: 'POST',
                body,
            }),
            invalidatesTags: (result, error, {id}) => [{type: 'Competition', id}, 'Competition'],
        }),
        getCrownGallery: builder.query({
            query: (id) => ({
                url: `competition/${id}/skiweek/crowns/`,
                method: 'GET',
            }),
            providesTags: (result, error, id) => [{type: 'Competition', id}],
        }),
        getSkiWeekByCompetition: builder.query({
            query: (id) => ({
                url: `competition/${id}/skiweek/`,
                method: 'GET',
            }),
            providesTags: (result, error, id) => [{type: 'Competition', id}],
        }),
        getHallArchive: builder.query({
            query: () => ({url: 'hall/archive/', method: 'GET'}),
            providesTags: ['Competition'],
        }),
        getHallPhotos: builder.query({
            query: ({offset = 0, limit = 24, competition} = {}) => ({
                url: 'hall/photos/',
                method: 'GET',
                params: {
                    offset,
                    limit,
                    ...(competition ? {competition} : {}),
                },
            }),
        }),
        logSkiSip: builder.mutation({

            query: ({id, amount, kind, confirm}) => ({
                url: `competition/${id}/skiweek/sips/`,
                method: 'POST',
                body: {amount, kind: kind || 'sambuca', confirm: Boolean(confirm)},
            }),
            invalidatesTags: (result, error, {id}) => [{type: 'Competition', id}, 'Competition'],
        }),
        postSkiCard: builder.mutation({
            query: ({id, body}) => ({
                url: `competition/${id}/skiweek/cards/`,
                method: 'POST',
                body,
                // Multipart photo. baseQuery also skips JSON when body is
                // FormData; the header keeps that obvious next to the call.
                ...(body instanceof FormData ? {headers: {'X-Skip-Content-Type': '1'}} : {}),
            }),
            invalidatesTags: (result, error, {id}) => [{type: 'Competition', id}, 'Competition'],
        }),
        postSkiMeter: builder.mutation({
            query: ({id, reading, verdict, lang}) => ({
                url: `competition/${id}/skiweek/meter/`,
                method: 'POST',
                body: {reading, verdict, lang},
            }),
            invalidatesTags: (result, error, {id}) => [{type: 'Competition', id}],
        }),
        raiseYellowCard: builder.mutation({
            query: ({id, entryId, reason}) => ({
                url: `competition/${id}/skiweek/sips/${entryId}/yellow/`,
                method: 'POST',
                body: {reason: reason || ''},
            }),
            invalidatesTags: (result, error, {id}) => [{type: 'Competition', id}, 'Competition'],
        }),
        ackYellowCard: builder.mutation({
            query: ({id, cardId}) => ({
                url: `competition/${id}/skiweek/yellow/${cardId}/ack/`,
                method: 'POST',
            }),
            invalidatesTags: (result, error, {id}) => [{type: 'Competition', id}, 'Competition'],
        }),
        undoSkiSip: builder.mutation({
            query: ({id, kind}) => ({
                url: `competition/${id}/skiweek/sips/`,
                method: 'DELETE',
                params: {kind: kind || 'sambuca'},
            }),
            invalidatesTags: (result, error, {id}) => [{type: 'Competition', id}, 'Competition'],
        }),
        voteExpeditionShortcut: builder.mutation({
            query: ({id, choice}) => ({
                url: `competition/${id}/expedition/shortcut-vote/`,
                method: 'POST',
                body: {choice},
            }),
            invalidatesTags: (result, error, {id}) => [{type: 'Competition', id}],
        }),
        addCompetition: builder.mutation({
            query: (newCompetition) => ({
                url: 'competition/',
                method: 'POST',
                body: newCompetition,
            }),
            invalidatesTags: ['Competition'],
        }),
        updateCompetition: builder.mutation({
            query: ({id, ...patch}) => ({
                url: `competition/${id}/`,
                method: 'PATCH',
                body: patch,
            }),
            invalidatesTags: (result, error, {id}) => [{type: 'Competition', id}],
        }),
        deleteCompetition: builder.mutation({
            query: (id) => ({
                url: `competition/${id}/`,
                method: 'DELETE',
            }),
            invalidatesTags: (result, error, id) => [{type: 'Competition', id}],
        }),
    }),
});

export const {
    useGetCompetitionsQuery,
    useGetCompetitionByIdQuery,
    useGetExpeditionByCompetitionQuery,
    useGetSquadBoostQuery,
    useLaunchSquadBoostMutation,
    useGetSkiWeekByCompetitionQuery,
    useGetCrownGalleryQuery,
    useGetHallArchiveQuery,
    useLazyGetHallPhotosQuery,
    useLogSkiSipMutation,
    usePostSkiCardMutation,
    usePostSkiMeterMutation,
    useUndoSkiSipMutation,
    useRaiseYellowCardMutation,
    useAckYellowCardMutation,
    useVoteExpeditionShortcutMutation,
    useAddCompetitionMutation,
    useUpdateCompetitionMutation,
    useDeleteCompetitionMutation,
} = competitionsApi;