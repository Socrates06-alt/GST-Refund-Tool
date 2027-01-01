// Starts the screens, and shows the one the address asks for
import { Component, html, render } from "./lib.js";
import { Message, NoScreen, sayProblem } from "./parts.js";
import { usePlace } from "./places.js";
import { ClientBox } from "./screens/client-box/index.js";
import { Clients } from "./screens/clients.js";
import { Export } from "./screens/export.js";
import { Files } from "./screens/files.js";
import { Review } from "./screens/review/index.js";
import { Tour } from "./tour.js";

const CLAIM_SCREENS = { files: Files, review: Review, export: Export }; // the names in the address

function Screen() {
  const [, client, part, claim, screen, side, only] = usePlace();
  const key = `${client}/${claim}/${screen ?? part}`; // so nothing of one claim is left on another's screen
  const ClaimScreen = CLAIM_SCREENS[screen];
  if (part === "claims" && ClaimScreen) return html`<${ClaimScreen} key=${key} client=${client} claim=${claim} side=${side} only=${only} />`;
  if (part === "new-claim") {
    const NewScreen = CLAIM_SCREENS[claim] ?? Files; // nothing is made yet, so there's no number
    return html`<${NewScreen} key=${key} client=${client} />`;
  }
  if (client) return html`<${ClientBox} key=${key} client=${client} />`;
  return html`<${Clients} />`;
}

class App extends Component {
  componentDidCatch(problem) {
    console.error(problem);
    this.setState({ problem });
  }

  render(_, { problem }) {
    return html`${problem ? html`<${NoScreen} problem=${problem} />` : html`<${Screen} />`}<${Tour} /><${Message} />`;
  }
}

addEventListener("unhandledrejection", (event) => {
  event.preventDefault();
  sayProblem(event.reason);
});
render(html`<${App} />`, document.getElementById("app"));
