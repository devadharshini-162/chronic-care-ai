import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import { Layout } from "../components/Layout";
import { DoctorWorkspacePage } from "../features/doctor-dashboard/DoctorWorkspacePage";
import { PatientSummaryPage } from "../features/patient-summary/PatientSummaryPage";

export function AppRoutes() {
  return (
    <Routes>
      <Route element={<Layout />}>
        <Route path="/" element={<Navigate to="/doctor" replace />} />
        <Route path="/doctor" element={<DoctorWorkspacePage />} />
        <Route path="/patient" element={<PatientSummaryPage />} />
      </Route>
    </Routes>
  );
}

export default function App() {
  return (
    <BrowserRouter>
      <AppRoutes />
    </BrowserRouter>
  );
}
