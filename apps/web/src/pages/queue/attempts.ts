/** The server gives up after so many failed attempts. */
const MOST = 3

/** "1 of 3" */
export const formatAttempts = (attempts: number) => `${attempts} of ${MOST}`
