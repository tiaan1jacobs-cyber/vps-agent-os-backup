import { useMemo, useState } from 'react'
import {
  instagramFormat,
  instagramMedia,
  instagramPublishCaption,
} from '../lib/instagramPreview'

function InstagramIcon({ children, label }) {
  return (
    <button type="button" className="instagram-icon-button" aria-label={label} title={label}>
      {children}
    </button>
  )
}

function HeartIcon() {
  return <svg viewBox="0 0 24 24" aria-hidden="true"><path d="M20.8 4.6a5.5 5.5 0 0 0-7.8 0L12 5.7l-1.1-1.1a5.5 5.5 0 0 0-7.8 7.8l1.1 1.1L12 21.3l7.8-7.8a5.5 5.5 0 0 0 1-8.9Z" /></svg>
}

function CommentIcon() {
  return <svg viewBox="0 0 24 24" aria-hidden="true"><path d="M21 11.5a8.4 8.4 0 0 1-9 8.5 9.8 9.8 0 0 1-4-.9L3 21l1.8-4.7A8.5 8.5 0 1 1 21 11.5Z" /></svg>
}

function ShareIcon() {
  return <svg viewBox="0 0 24 24" aria-hidden="true"><path d="m22 2-7 20-4-9-9-4 20-7Z" /><path d="M22 2 11 13" /></svg>
}

function BookmarkIcon() {
  return <svg viewBox="0 0 24 24" aria-hidden="true"><path d="M5 3h14v18l-7-5-7 5V3Z" /></svg>
}

function MoreIcon() {
  return <svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="5" cy="12" r="1.5" /><circle cx="12" cy="12" r="1.5" /><circle cx="19" cy="12" r="1.5" /></svg>
}

function Profile({ item, light = false }) {
  const username = item.instagram_username || 'truly_group_south_africa'
  return (
    <div className={`instagram-profile ${light ? 'on-media' : ''}`}>
      {item.instagram_profile_image_url ? (
        <img className="instagram-avatar" src={item.instagram_profile_image_url} alt="TrulyBlue Instagram profile" />
      ) : (
        <div className="instagram-avatar instagram-avatar-fallback">T</div>
      )}
      <div className="instagram-profile-copy">
        <strong>{username}</strong>
        <span>{item.instagram_location || 'TrulyBlue'}</span>
      </div>
    </div>
  )
}

function MediaItem({ media, item }) {
  const [failed, setFailed] = useState(false)
  if (!media || failed) {
    return <div className="instagram-media-fallback">Exact publish media is unavailable</div>
  }
  if (media.kind === 'video') {
    return (
      <video
        className="instagram-media-item"
        src={media.url}
        poster={item.preview_image_url || undefined}
        controls
        playsInline
        preload="metadata"
        onClick={(event) => event.stopPropagation()}
        onError={() => setFailed(true)}
      >
        Your browser cannot play this Instagram video preview.
      </video>
    )
  }
  return (
    <img
      className="instagram-media-item"
      src={media.url}
      alt={item.alt_text || item.asset_name}
      loading="eager"
      onError={() => setFailed(true)}
    />
  )
}

export default function InstagramPostPreview({ item }) {
  const format = instagramFormat(item)
  const media = useMemo(() => instagramMedia(item), [item])
  const caption = instagramPublishCaption(item)
  const [activeIndex, setActiveIndex] = useState(0)
  const [captionOpen, setCaptionOpen] = useState(false)
  const activeMedia = media[Math.min(activeIndex, Math.max(media.length - 1, 0))]
  const isCarousel = media.length > 1

  if (format.kind === 'story') {
    return (
      <section className="instagram-preview instagram-story" aria-label="Instagram Story preview">
        <div className="instagram-story-media" style={{ aspectRatio: format.aspect }}>
          <MediaItem media={activeMedia} item={item} />
          <div className="instagram-story-shade" />
          <div className="instagram-story-progress"><span /></div>
          <div className="instagram-story-header">
            <Profile item={item} light />
            <span className="instagram-story-time">now</span>
            <span className="instagram-story-more"><MoreIcon /></span>
          </div>
          <div className="instagram-story-footer">
            <span>Send message</span>
            <HeartIcon />
            <ShareIcon />
          </div>
        </div>
        <div className="instagram-preview-note">Story · exact 9:16 publish frame</div>
      </section>
    )
  }

  return (
    <section className="instagram-preview instagram-feed" aria-label={`Instagram ${format.label} preview`}>
      <header className="instagram-post-header">
        <Profile item={item} />
        <span className="instagram-more"><MoreIcon /></span>
      </header>

      <div className="instagram-post-media" style={{ aspectRatio: format.aspect }}>
        <MediaItem media={activeMedia} item={item} />
        {isCarousel && (
          <>
            {activeIndex > 0 && (
              <button className="instagram-carousel-arrow previous" type="button" aria-label="Previous media" onClick={() => setActiveIndex((index) => index - 1)}>‹</button>
            )}
            {activeIndex < media.length - 1 && (
              <button className="instagram-carousel-arrow next" type="button" aria-label="Next media" onClick={() => setActiveIndex((index) => index + 1)}>›</button>
            )}
            <span className="instagram-carousel-count">{activeIndex + 1}/{media.length}</span>
          </>
        )}
      </div>

      <div className="instagram-post-actions">
        <div>
          <InstagramIcon label="Like"><HeartIcon /></InstagramIcon>
          <InstagramIcon label="Comment"><CommentIcon /></InstagramIcon>
          <InstagramIcon label="Share"><ShareIcon /></InstagramIcon>
        </div>
        {isCarousel && (
          <div className="instagram-carousel-dots" aria-label={`Media ${activeIndex + 1} of ${media.length}`}>
            {media.map((entry, index) => <span key={`${entry.url}-${index}`} className={index === activeIndex ? 'active' : ''} />)}
          </div>
        )}
        <InstagramIcon label="Save"><BookmarkIcon /></InstagramIcon>
      </div>

      <div className="instagram-post-copy">
        <div className={`instagram-caption ${captionOpen ? 'open' : ''}`}>
          <strong>{item.instagram_username || 'truly_group_south_africa'}</strong>{' '}
          <span>{caption}</span>
        </div>
        {caption.length > 120 && (
          <button type="button" className="instagram-more-caption" onClick={() => setCaptionOpen((open) => !open)}>
            {captionOpen ? 'less' : 'more'}
          </button>
        )}
        <div className="instagram-publish-time">Not published yet · {format.label} preview</div>
      </div>
    </section>
  )
}
