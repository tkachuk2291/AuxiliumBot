import { createRoot } from "react-dom/client";
import App from "./App.jsx";
import { setupTelegram } from "./lib/tg";
import "./index.css";

setupTelegram();
createRoot(document.getElementById("root")).render(<App />);
