const PATHS = {
  overview: 'M4 20V10M10 20V4M16 20v-7M21 20H3',
  queue: 'M4 6h16M4 12h16M4 18h10',
  reviews: 'M5 4h14v16H5zM8 9h8M8 13h5M9 17l1.500 1L13 15.500',
  pullRequests: 'M6 8v12M6 8a2 2 0 100-4 2 2 0 000 4zM18 20a2 2 0 100-4 2 2 0 000 4zM18 16V9a3 3 0 00-3-3h-4M13 3l-3 3 3 3',
  repositories: 'M5 4h13v16H7a2 2 0 01-2-2zM5 18a2 2 0 012-2h11',
  subscription: 'M4 18a9 9 0 1116 0M12 15l4-5',
  log: 'M3 5h18v14H3zM7 9l3 3-3 3M12 15h4',
  settings: 'M4 7h9M17 7h3M4 17h3M11 17h9M15 9.500a2.500 2.500 0 100-5 2.500 2.500 0 000 5zM9 19.500a2.500 2.500 0 100-5 2.500 2.500 0 000 5z',
  account: 'M12 11a4 4 0 100-8 4 4 0 000 8zM4 21c0-4 4-6 8-6s8 2 8 6',
  bot: 'M5 9h14v10H5zM12 9V5M9 13v2M15 13v2M2 13v3M22 13v3',
  theme: 'M12 16a4 4 0 100-8 4 4 0 000 8zM12 2v2M12 20v2M2 12h2M20 12h2M5 5l1.500 1.500M17.500 17.500L19 19M19 5l-1.500 1.500M6.500 17.500L5 19',
  menu: 'M4 7h16M4 12h16M4 17h16',
  add: 'M12 5v14M5 12h14',
  repeat: 'M4 12a8 8 0 108-8H6M9 1L6 4l3 3',
  external: 'M14 4h6v6M20 4l-9 9M18 14v6H4V6h6',
  warning: 'M12 4L2 20h20zM12 10v5M12 17.500v.5',
  back: 'M15 5l-7 7 7 7',
  signOut: 'M10 4H4v16h6M15 8l4 4-4 4M19 12H9',
  search: 'M10.500 17a6.500 6.500 0 100-13 6.500 6.500 0 000 13zM20 20l-4.900-4.900',
  close: 'M6 6l12 12M18 6L6 18',
}

export type IconName = keyof typeof PATHS

/** A sign next to a text. It has no text of its own. */
export function Icon({ name }: { name: IconName }) {
  return (
    <svg className="icon" viewBox="0 0 24 24" aria-hidden="true">
      <path d={PATHS[name]} />
    </svg>
  )
}
