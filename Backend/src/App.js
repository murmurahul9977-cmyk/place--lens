import "./App.css";
import { BrowserRouter, Routes, Route } from "react-router-dom";
import PlaceLens from "./pages/PlaceLens";

function App() {
  return (
    <div className="App bg-topo grain min-h-screen text-white">
      <BrowserRouter>
        <Routes>
          <Route path="/" element={<PlaceLens />} />
        </Routes>
      </BrowserRouter>
    </div>
  );
}

export default App;
