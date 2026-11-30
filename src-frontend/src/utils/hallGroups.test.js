import {describe, expect, it} from "vitest";
import {groupHallPhotos} from "./hallGroups";

describe("hall photo groups", () => {
    it("keeps challenges in newest-photo order", () => {
        const groups = groupHallPhotos([
            {id: 3, competition_id: 9, competition_name: "Last year"},
            {id: 2, competition_id: 4, competition_name: "Spring"},
            {id: 1, competition_id: 9, competition_name: "Last year"},
        ]);
        expect(groups.map((group) => group.id)).toEqual([9, 4]);
        expect(groups[0].photos.map((photo) => photo.id)).toEqual([3, 1]);
    });
});
