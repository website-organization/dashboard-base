export type CollectionStage = "locations" | "controls" | "backgrounds";

export class CollectionFailure extends Error {
  constructor(
    readonly stage: CollectionStage,
    readonly subjectId: string,
    error: unknown,
  ) {
    const message = error instanceof Error ? error.message : "";
    super(/^FUNCTION_[A-Z_]{1,60}$/u.test(message) ? message : "FUNCTION_COLLECTION_BROWSER_ACTION_FAILED");
  }
}

export async function collectionStep<T>(stage: CollectionStage, subjectId: string, task: () => Promise<T>): Promise<T> {
  try {
    return await task();
  } catch (error) {
    throw new CollectionFailure(stage, subjectId, error);
  }
}
