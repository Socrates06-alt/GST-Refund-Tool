// Starts the screens, and shows the one the address asks for
import { Component, html, render } from "./lib.js";
import { Message, NoScreen, sayProblem } from "./parts.js";
import { usePlace } from "./places.js";
import { ClientBox } from "./screens/client-box/index.js";
import { Clients } from "./screens/clients.js";
import { Export } from "./screens/export.js";
import { NewClaim } from "./screens/new-claim.js";
import { Review } from "./screens/review/index.js";
import { Upload } from "./screens/upload.js";

const CLAIM_SCREENS = { upload: Upload, review: Review, export: Export };

function Screen() {
  const [, client, part, claim, screen] = usePlace();
  const key = `${client}/${claim}/${screen ?? part}`; // so nothing of one claim is left on another's screen
  const ClaimScreen = CLAIM_SCREENS[screen];
  if (part === "claims" && ClaimScreen) return html`<${ClaimScreen} key=${key} client=${client} claim=${claim} />`;
  if (part === "new-claim") return html`<${NewClaim} key=${key} client=${client} />`;
  if (client) return html`<${ClientBox} key=${key} client=${client} />`;
  return html`<${Clients} />`;
}

class App extends Component {
  componentDidCatch(problem) {
    console.error(problem);
    this.setState({ problem });
  }

  render(_, { problem }) {
    return html`${problem ? html`<${NoScreen} problem=${problem} />` : html`<${Screen} />`}<${Message} />`;
  }
}

addEventListener("unhandledrejection", (event) => {
  event.preventDefault();
  sayProblem(event.reason);
});
render(html`<${App} />`, document.getElementById("app"));
