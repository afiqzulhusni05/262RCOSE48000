/** A plain calendar outline (the menu's Bookings icon), instead of the 📅 emoji, which phones draw with a date on it. */
export default function CalendarIcon() {
  return (
    <svg className="calicon" viewBox="0 0 24 24" width="1em" height="1em" fill="none" stroke="currentColor" strokeWidth="2"
      strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" focusable="false">
      <path d="M5 5h14a1 1 0 0 1 1 1v13a1 1 0 0 1-1 1H5a1 1 0 0 1-1-1V6a1 1 0 0 1 1-1zM16 3v4M8 3v4M4 10h16" />
    </svg>
  );
}
