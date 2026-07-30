import { useState } from 'react'
import { IconGlasses } from './Icons'

// Small square thumbnail with branded fallback.
export default function Thumb({ item, size = 46 }) {
  const [failed, setFailed] = useState(false)
  if (failed || !item.preview_image_url) {
    return (
      <div className="thumb-fallback" style={{ width: size, height: size }}>
        <IconGlasses width={size * 0.4} height={size * 0.4} />
      </div>
    )
  }
  return (
    <img
      className="thumb"
      style={{ width: size, height: size }}
      src={item.preview_image_url}
      alt=""
      loading="lazy"
      onError={() => setFailed(true)}
    />
  )
}
