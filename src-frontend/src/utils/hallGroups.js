/** Group a newest-first photo list by challenge, keeping that order. */
export function groupHallPhotos(photos) {
    const groups = [];
    const index = new Map();
    for (const photo of photos || []) {
        const key = photo?.competition_id;
        let group = index.get(key);
        if (!group) {
            group = {id: key, name: photo.competition_name || "Challenge", photos: []};
            index.set(key, group);
            groups.push(group);
        }
        group.photos.push(photo);
    }
    return groups;
}
