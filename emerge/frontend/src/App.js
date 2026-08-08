import { useEffect, useState } from "react";
import "@/App.css";
import { BrowserRouter, Routes, Route } from "react-router-dom";
import RegistrationFlow from "@/pages/RegistrationFlow";
import PatientDashboard from "@/pages/PatientDashboard";
import DataUpload from "@/pages/DataUpload";
import { Toaster } from "@/components/ui/sonner";

export const API = "http://localhost:8001/api";

function App() {
  return (
    <div className="App">
      <BrowserRouter>
        <Routes>
          <Route path="/" element={<RegistrationFlow />} />
          <Route path="/dashboard/:patientId" element={<PatientDashboard />} />
          <Route path="/admin/upload" element={<DataUpload />} />
        </Routes>
      </BrowserRouter>
      <Toaster position="top-right" />
    </div>
  );
}

export default App;
