import { record } from "./function-values.js";

export interface CollectionSearchCoordinates {
  latitude: number;
  longitude: number;
  extent?: number[];
}

function coordinates(value: unknown, length: number): value is number[] {
  return (
    Array.isArray(value) &&
    value.length === length &&
    value.every((part, index) => typeof part === "number" && Number.isFinite(part) && Math.abs(part) <= (index % 2 ? 85 : 180))
  );
}

export function collectionSearchCoordinates(body: Buffer): CollectionSearchCoordinates {
  const value = record(JSON.parse(body.toString("utf8")) as unknown);
  if (!Array.isArray(value.features) || !value.features.length) throw new Error("FUNCTION_COLLECTION_SEARCH_RESULT_MISSING");
  const first = record(value.features[0]),
    geometry = record(first.geometry),
    properties = record(first.properties);
  if (geometry.type !== "Point" || !coordinates(geometry.coordinates, 2)) throw new Error("FUNCTION_COLLECTION_SEARCH_RESULT_INVALID");
  if (properties.extent !== undefined && !coordinates(properties.extent, 4)) throw new Error("FUNCTION_COLLECTION_SEARCH_EXTENT_INVALID");
  return { longitude: geometry.coordinates[0], latitude: geometry.coordinates[1], ...(properties.extent ? { extent: properties.extent } : {}) };
}
