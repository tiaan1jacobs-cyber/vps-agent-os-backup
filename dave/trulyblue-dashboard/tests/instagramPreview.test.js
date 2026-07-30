import test from 'node:test'
import assert from 'node:assert/strict'

import {
  instagramFormat,
  instagramMedia,
  instagramPublishCaption,
} from '../src/lib/instagramPreview.js'

test('reel preview uses the exact packaged video in a 9:16 frame', () => {
  const item = {
    post_type: 'reel',
    preview_media: [{ kind: 'video', url: '/api/media?path=reel.mp4', path: '/tmp/reel.mp4' }],
  }

  assert.deepEqual(instagramFormat(item), { kind: 'reel', aspect: '9 / 16', label: 'Reel' })
  assert.deepEqual(instagramMedia(item), item.preview_media)
})

test('feed preview uses a 4:5 frame and exact publish caption', () => {
  const item = {
    post_type: 'static',
    preview_image_url: '/api/media?path=feed.jpg',
    publish_caption: 'Hook\n\nCaption\n\nCTA\n\n#TrulyBlue #Eyewear',
  }

  assert.deepEqual(instagramFormat(item), { kind: 'feed', aspect: '4 / 5', label: 'Post' })
  assert.deepEqual(instagramMedia(item), [{ kind: 'image', url: item.preview_image_url }])
  assert.equal(instagramPublishCaption(item), item.publish_caption)
})

test('story preview uses a 9:16 frame', () => {
  assert.deepEqual(instagramFormat({ post_type: 'story' }), {
    kind: 'story',
    aspect: '9 / 16',
    label: 'Story',
  })
})
