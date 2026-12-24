import { BrowserRouter, Routes, Route } from 'react-router-dom'
import Feed from './pages/Feed'
import StoryDetail from './pages/TopicDetail'

export default function App() {
  return (
    <BrowserRouter>
      <Routes>
        <Route path="/" element={<Feed />} />
        <Route path="/story/:slug" element={<StoryDetail />} />
      </Routes>
    </BrowserRouter>
  )
}
