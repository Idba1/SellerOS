import { useEffect, useState } from 'react'

type Props = {
  label: string
  currentUrl?: string | null
  busy?: boolean
  multiple?: boolean
  onFiles: (files: File[]) => void
  onRemove?: () => void
}

export function ImageUploader({ label, currentUrl, busy = false, multiple = false, onFiles, onRemove }: Props) {
  const [preview, setPreview] = useState<string | null>(currentUrl ?? null)
  useEffect(() => { setPreview(currentUrl ?? null) }, [currentUrl])
  function select(files: FileList | null) {
    const chosen = Array.from(files ?? [])
    if (!chosen.length) return
    const valid = chosen.filter(file => ['image/jpeg', 'image/png', 'image/webp'].includes(file.type) && file.size <= 2 * 1024 * 1024)
    if (!valid.length) return
    const url = URL.createObjectURL(valid[0]); setPreview(url); onFiles(valid)
  }
  useEffect(() => () => { if (preview?.startsWith('blob:')) URL.revokeObjectURL(preview) }, [preview])
  return <div className="image-uploader" aria-label={label}>
    <div className="image-uploader-preview">{preview ? <img src={preview} alt="" /> : <span aria-hidden="true">{label.charAt(0)}</span>}</div>
    <div><strong>{label}</strong><p>JPEG, PNG or WebP · max 2 MB</p>
      <label className="button button-secondary image-upload-label">{busy ? 'Saving…' : currentUrl ? 'Replace image' : 'Choose image'}<input type="file" accept="image/jpeg,image/png,image/webp" multiple={multiple} hidden disabled={busy} onChange={event => { select(event.target.files); event.currentTarget.value = '' }} /></label>
      {onRemove && currentUrl ? <button className="text-button" type="button" onClick={onRemove} disabled={busy}>Remove</button> : null}
    </div>
  </div>
}
