import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import Admin from "./Admin";
import App from "./App";
import "./styles.css";

// /email is the owner's hidden page (who made videos). Every other address shows the tool.
const isAdmin = window.location.pathname.replace(/\/+$/, "") === "/email";

createRoot(document.getElementById("root")!).render(<StrictMode>{isAdmin ? <Admin /> : <App />}</StrictMode>);
