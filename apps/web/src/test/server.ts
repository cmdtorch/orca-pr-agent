/** The played server of the tests, the same in jsdom and in Chromium. A test says what it answers:
 *
 *    server.use(http.get('/api/v1/queue', () => HttpResponse.json([])))
 */
export { network as server } from 'virtual:msw'
