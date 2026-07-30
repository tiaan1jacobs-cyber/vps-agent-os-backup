import { useState } from 'react'
import { IconGlasses, IconPlay } from './Icons'

const typeLabel = (postType) => {
  if (postType === 'reel') return 'Reel'
  if (postType === 'story') return 'Story'
  if (postType === 'carousel') return 'Carousel'
  return 'Post'
}

function PreviewImage({ item, failed, setFailed }) {
  if (failed || !item.preview_image_url) {
    return <div className="media-fallback"><IconGlasses width={44} height={44} strokeWidth={1.4} /></div>
  }
  return <img src={item.preview_image_url} alt={item.asset_name} loading="lazy" onError={() => setFailed(true)} />
}

function PreviewHeader({ story = false }) {
  return (
    <div className={`ig-header ${story ? 'ig-header-story' : ''}`}>
      <div className="ig-avatar">TB</div>
      <div className="ig-account"><strong>trulyblue</strong>{story && <span>· 2h</span>}</div>
      <div className="ig-more">•••</div>
    </div>
  )
}

function FeedPreview({ item, failed, setFailed, playing, setPlaying, isVideo }) {
  return (
    <div className="ig-surface ig-feed">
      <PreviewHeader />
      <div className="ig-feed-media">
        {playing && isVideo ? <video src={item.preview_video_url} poster={item.preview_image_url} controls autoPlay onError={() => setFailed(true)} /> : <PreviewImage item={item} failed={failed} setFailed={setFailed} />}
        {item.cover_text && <div className="ig-cover-text">{item.cover_text}</div>}
        {isVideo && !playing && <button className="play-btn" title="Play video preview" onClick={() => setPlaying(true)}><IconPlay width={22} height={22} /></button>}
        {item.post_type === 'carousel' && <span className="ig-carousel-count">1 / 5</span>}
      </div>
      <div className="ig-actions"><span>♡</span><span>◯</span><span>⌁</span><span className="ig-save">▢</span></div>
      <div className="ig-feed-copy"><strong>trulyblue</strong> {item.hook}</div>
      <div className="ig-muted">View all comments</div>
    </div>
  )
}

function ReelPreview({ item, failed, setFailed, playing, setPlaying, isVideo }) {
  return (
    <div className="ig-surface ig-reel">
      <div className="ig-reel-media">
        {playing && isVideo ? <video src={item.preview_video_url} poster={item.preview_image_url} controls autoPlay onError={() => setFailed(true)} /> : <PreviewImage item={item} failed={failed} setFailed={setFailed} />}
        <div className="ig-reel-top"><span>Reels</span><span>⌕</span></div>
        {item.cover_text && <div className="ig-cover-text ig-reel-cover">{item.cover_text}</div>}
        {isVideo && !playing && <button className="play-btn" title="Play video preview" onClick={() => setPlaying(true)}><IconPlay width={22} height={22} /></button>}
        <div className="ig-reel-rail"><span>♡<small>1.2k</small></span><span>◯<small>42</small></span><span>⌁</span><span>•••</span></div>
        <div className="ig-reel-copy"><strong>@trulyblue</strong><div>{item.caption}</div><small>♫ original audio · TrulyBlue</small></div>
      </div>
    </div>
  )
}

function StoryPreview({ item, failed, setFailed }) {
  return (
    <div className="ig-surface ig-story">
      <div className="ig-story-media">
        <PreviewImage item={item} failed={failed} setFailed={setFailed} />
        <div className="ig-story-progress"><i /><i /><i /></div>
        <PreviewHeader story />
        {item.cover_text && <div className="ig-story-title">{item.cover_text}</div>}
        <div className="ig-story-prompt">{item.cta || 'Tap to learn more'} <span>›</span></div>
        <div className="ig-story-reply">Reply to trulyblue… <span>⌁</span></div>
      </div>
    </div>
  )
}

// Central preview rendered in familiar Instagram-style Feed, Reel, and Story chrome.
export default function MediaPreview({ item, children }) {
  const [failed, setFailed] = useState(false)
  const [playing, setPlaying] = useState(false)
  const isVideo = Boolean(item.preview_video_url)
  const postType = item.post_type || 'static'

  return (
    <div className="media">
      <div className="ig-preview-label"><span>Instagram preview</span><b>{typeLabel(postType)}</b>{children}</div>
      {postType === 'reel' ? <ReelPreview item={item} failed={failed} setFailed={setFailed} playing={playing} setPlaying={setPlaying} isVideo={isVideo} /> : postType === 'story' ? <StoryPreview item={item} failed={failed} setFailed={setFailed} /> : <FeedPreview item={item} failed={failed} setFailed={setFailed} playing={playing} setPlaying={setPlaying} isVideo={isVideo} />}
    </div>
  )
}
