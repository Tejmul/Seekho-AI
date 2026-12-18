import { Suspense } from "react";
import ReportPage from "@/components/ReportPage";

// The report is stored in the student's browser, so the page reads its id on the client.
export default function Page() {
  return <Suspense fallback={null}><ReportPage /></Suspense>;
}
