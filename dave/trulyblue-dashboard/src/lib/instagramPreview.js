const VIDEO_EXTENSIONS = /\.(mp4|mov|m4v|webm)(?:$|\?)/i

export function instagramFormat(item) {
  const postType = String(item?.post_type || '').toLowerCase()
  if (postType === 'reel') return { kind: 'reel', aspect: '9 / 16', label: 'Reel' }
  if (postType === 'story') return { kind: 'story', aspect: '9 / 16', label: 'Story' }
  return { kind: 'feed', aspect: '4 / 5', label: postType === 'carousel' ? 'Carousel' : 'Post' }
}

export function instagramMedia(item) {
  if (Array.isArray(item?.preview_media) && item.preview_media.length > 0) {
    return item.preview_media.filter((media) => media?.url)
  }
  if (item?.preview_video_url) return [{ kind: 'video', url: item.preview_video_url }]
  if (item?.preview_image_url) {
    const kind = VIDEO_EXTENSIONS.test(item.preview_image_url) ? 'video' : 'image'
    return [{ kind, url: item.preview_image_url }]
  }
  return []
}

export function instagramPublishCaption(item) {
  if (typeof item?.publish_caption === 'string') return item.publish_caption
  const hashtags = Array.isArray(item?.hashtags) ? item.hashtags.join(' ') : ''
  return [item?.hook, item?.caption, item?.cta, hashtags]
    .map((part) => String(part || '').trim())
    .filter(Boolean)
    .join('\n\n')
}
