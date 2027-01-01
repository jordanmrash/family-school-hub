import { useState } from "react";
import { Connect, Field, Out, Steps } from "./forms";

export function CalendarForm({ saved, onSaved }: { saved: boolean; onSaved: () => void }) {
  const [address, setAddress] = useState("");
  return (
    <Connect
      saved={saved}
      savedText="Google Calendar is connected"
      button="Connect calendar"
      busy="Checking…"
      onSaved={() => {
        setAddress("");
        onSaved();
      }}
      body={() => ({ kind: "calendar", address })}
    >
      <Steps
        items={[
          <>
            On a computer, open <Out to="https://calendar.google.com/calendar/r/settings">Google Calendar settings</Out>
            .
          </>,
          "On the left, under “Settings for my calendars”, choose the calendar you want.",
          "Choose “Integrate calendar”.",
          "Copy the “Secret address in iCal format” and paste it below.",
        ]}
      />
      <Field
        label="Secret address in iCal format"
        type="password"
        value={address}
        onChange={e => setAddress(e.target.value)}
        hint="Read-only. Anyone with this address can see that calendar, so don’t share it. Google’s Reset button there turns it off."
        required
      />
    </Connect>
  );
}
