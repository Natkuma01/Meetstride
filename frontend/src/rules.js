// The five community rules, from the Figma prototype ("Before you continue").
// Agreement is remembered in this browser only. There are no accounts.

export const RULES = [
  {
    title: 'Respect people and their privacy.',
    text: 'Use respectful language and keep private information out of listings.',
  },
  {
    title: 'Check the original source.',
    text: "Check the organizer's page for updates and registration.",
  },
  {
    title: 'Understand listing review.',
    text: 'Pending listings await review. Approved listings have passed it.',
  },
  {
    title: 'Share relevant events.',
    text: 'Share NYC or virtual events about learning, careers or networking.',
  },
  {
    title: 'Protect your own privacy.',
    text: "Don't enter sensitive personal details into any submission field; only include what's needed for the public listing.",
  },
]

const STORAGE_NAME = 'rulesAccepted'

export const hasAgreed = () => localStorage.getItem(STORAGE_NAME) === 'yes'
export const agree = () => localStorage.setItem(STORAGE_NAME, 'yes')

/** Pages that need agreement first: the calendar, event details and the form. */
export const isProtected = (path) => path === '/calendar' || path.startsWith('/events/')
