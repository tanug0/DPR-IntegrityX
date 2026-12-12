import { useState } from 'react';
import Layout from './components/Layout.jsx';
import DashboardPage from './pages/DashboardPage.jsx';
import DocumentsPage from './pages/DocumentsPage.jsx';
import ValidationPage from './pages/ValidationPage.jsx';
import FindingsPage from './pages/FindingsPage.jsx';
import ReportsPage from './pages/ReportsPage.jsx';

const PAGE_COMPONENTS = {
  dashboard: DashboardPage,
  documents: DocumentsPage,
  validation: ValidationPage,
  findings: FindingsPage,
  reports: ReportsPage,
};

export default function App() {
  const [activePage, setActivePage] = useState('dashboard');
  const ActiveComponent = PAGE_COMPONENTS[activePage] || DashboardPage;

  return (
    <Layout activePage={activePage} onSelectPage={setActivePage}>
      <ActiveComponent />
    </Layout>
  );
}
