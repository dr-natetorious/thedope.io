export interface StoryCard {
  id: number
  slug: string
  headline: string
  category: string
  tldr: string | null
  delta: string | null
  image_url: string | null
  article_count: number
  first_published: string
  last_updated: string
}

export interface StorySource {
  id: number
  citation_number: number
  url: string
  title: string | null
  outlet: string | null
  author: string | null
  published_at: string | null
}

export interface StoryUpdate {
  id: number
  delta: string
  created_at: string
}

export interface StoryDetail {
  story: StoryCard & { body: string | null }
  sources: StorySource[]
  updates: StoryUpdate[]
}
