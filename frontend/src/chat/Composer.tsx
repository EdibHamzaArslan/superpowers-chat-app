import { useState } from 'react'

export default function Composer({
  streaming,
  disabled,
  onSend,
  onStop,
}: {
  streaming: boolean
  disabled: boolean
  onSend(content: string): void
  onStop(): void
}) {
  const [text, setText] = useState('')

  function submit() {
    const content = text.trim()
    if (!content || streaming || disabled) return
    setText('')
    onSend(content)
  }

  return (
    <div className="flex items-end gap-2 border-t p-4">
      <textarea
        aria-label="Message"
        value={text}
        rows={2}
        onChange={(e) => setText(e.target.value)}
        onKeyDown={(e) => {
          if (e.key === 'Enter' && !e.shiftKey) {
            e.preventDefault()
            submit()
          }
        }}
        placeholder="Ask something..."
        className="flex-1 resize-none rounded border px-3 py-2"
      />
      {streaming ? (
        <button onClick={onStop} className="rounded border px-4 py-2">
          Stop
        </button>
      ) : (
        <button
          onClick={submit}
          disabled={disabled || !text.trim()}
          className="rounded bg-black px-4 py-2 text-white disabled:opacity-50"
        >
          Send
        </button>
      )}
    </div>
  )
}
