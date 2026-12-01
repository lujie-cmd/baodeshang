import { NavLink, Route, Routes } from "react-router-dom";
import ChatPage from "./pages/ChatPage";
import JobsPage from "./pages/JobsPage";
import JobDetailPage from "./pages/JobDetailPage";
import ProfilePage from "./pages/ProfilePage";
import TrackerPage from "./pages/TrackerPage";
import ComparePage from "./pages/ComparePage";
import EvalPage from "./pages/EvalPage";
import AboutPage from "./pages/AboutPage";
import LoginPage from "./pages/LoginPage";

const NAV = [
  { to: "/", label: "对话", end: true },
  { to: "/jobs", label: "岗位库" },
  { to: "/profile", label: "我的画像" },
  { to: "/tracker", label: "收藏与投递" },
  { to: "/compare", label: "岗位对比" },
  { to: "/eval", label: "可信评测" },
  { to: "/about", label: "关于与边界" },
];

const MOBILE = NAV.slice(0, 4);

export default function App() {
  return (
    <div className="shell">
      <aside className="sidebar">
        <div className="brand">
          <strong>报得上</strong>
          <span>BAODESHANG</span>
        </div>
        <nav className="nav">
          {NAV.map((item) => (
            <NavLink
              key={item.to}
              to={item.to}
              end={item.end}
              className={({ isActive }) => (isActive ? "active" : "")}
            >
              {item.label}
            </NavLink>
          ))}
        </nav>
        <div className="sidebar-foot">
          央国企校招 AI 求职助手
          <br />
          数据来自职点迷津公开页面
          <br />
          报名资格以原始公告为准
        </div>
      </aside>

      <main className="main">
        <Routes>
          <Route path="/" element={<ChatPage />} />
          <Route path="/jobs" element={<JobsPage />} />
          <Route path="/jobs/:id" element={<JobDetailPage />} />
          <Route path="/profile" element={<ProfilePage />} />
          <Route path="/tracker" element={<TrackerPage />} />
          <Route path="/compare" element={<ComparePage />} />
          <Route path="/eval" element={<EvalPage />} />
          <Route path="/about" element={<AboutPage />} />
          <Route path="/login" element={<LoginPage />} />
        </Routes>
      </main>

      <nav className="mobile-nav">
        {MOBILE.map((item) => (
          <NavLink key={item.to} to={item.to} end={item.end}>
            {item.label}
          </NavLink>
        ))}
      </nav>
    </div>
  );
}
