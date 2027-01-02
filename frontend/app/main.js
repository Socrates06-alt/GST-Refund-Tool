// Starts the screens, and shows the one the address asks for
import { api } from "./api.js";
import { Component, html, render, useEffect } from "./lib.js";
import { Message, NoScreen, sayProblem, useLoaded } from "./parts.js";
import { usePlace } from "./places.js";
import { ClientBox } from "./screens/client-box/index.js";
import { Clients } from "./screens/clients.js";
import { Export } from "./screens/export.js";
import { Files } from "./screens/files.js";
import { Review } from "./screens/review/index.js";
import { SignIn } from "./screens/sign-in.js";
import { Stage } from "./stage.js";
import { Tour } from "./tour.js";

const CLAIM_SCREENS = { files: Files, review: Review, export: Export }; // the names in the address

function Screen() {
  const place = usePlace();
  const [, client, part, claim, screen, side, only] = place;
  const id = `${client}/${claim}/${screen ?? part}`; // so nothing of one claim is left on another's screen
  const draw = () => {
    const ClaimScreen = CLAIM_SCREENS[screen];
    if (part === "claims" && ClaimScreen) return html`<${ClaimScreen} client=${client} claim=${claim} side=${side} only=${only} />`;
    if (part === "new-claim") {
      const NewScreen = CLAIM_SCREENS[claim] ?? Files; // nothing is made yet, so there's no number
      return html`<${NewScreen} client=${client} />`;
    }
    return client ? html`<${ClientBox} client=${client} />` : html`<${Clients} />`;
  };
  return html`<${Stage} id=${id} place=${place.join("/")}>${draw()}<//>`;
}

/** Nothing else is drawn until someone is signed in. The address stays, so they go on where they were. */
function Door() {
  const account = useLoaded(() => api.get("/sign-in"), []);
  useEffect(() => {
    addEventListener("signed-out", account.again);
    return () => removeEventListener("signed-out", account.again);
  }, []);
  if (account.problem) return html`<${NoScreen} problem=${account.problem} />`;
  if (!account.value) return null;
  if (!account.value.email) return html`<${SignIn} canAdd=${account.value.can_add} isNew=${account.value.is_new} onSignedIn=${account.set} />`;
  return html`<${Screen} /><${Tour} />`;
}

class App extends Component {
  componentDidCatch(problem) {
    console.error(problem);
    this.setState({ problem });
  }

  render(_, { problem }) {
    return html`${problem ? html`<${NoScreen} problem=${problem} />` : html`<${Door} />`}<${Message} />`;
  }
}

addEventListener("unhandledrejection", (event) => {
  event.preventDefault();
  sayProblem(event.reason);
});
render(html`<${App} />`, document.getElementById("app"));
