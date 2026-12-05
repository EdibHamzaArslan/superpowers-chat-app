import Markdown from 'react-markdown'
import rehypeHighlight from 'rehype-highlight'
import remarkGfm from 'remark-gfm'
import 'highlight.js/styles/github.css'
import type { Message } from '../api/types'

const NOTICES = {
  error: 'The model returned an error before finishing this answer.',
  partial: 'Stopped early - this answer is partial.',
} as const

export default function MessageView({ message }: { message: Message }) {
  if (message.role === 'user') {
    return (
      <div className="flex justify-end">
        <div className="max-w-[80%] rounded-2xl bg-gray-100 px-4 py-2 whitespace-pre-wrap">
          {message.content}
        </div>
      </div>
    )
  }
  return (
    <div className="space-y-1">
      {message.model && (
        <div className="text-xs text-gray-500">{message.model}</div>
      )}
      <div className="space-y-2 [&_a]:underline [&_code]:text-sm [&_ol]:list-decimal [&_ol]:pl-6 [&_pre]:overflow-x-auto [&_pre]:rounded [&_pre]:bg-gray-50 [&_pre]:p-3 [&_table]:border-collapse [&_td]:border [&_td]:px-2 [&_th]:border [&_th]:px-2 [&_ul]:list-disc [&_ul]:pl-6">
        <Markdown remarkPlugins={[remarkGfm]} rehypePlugins={[rehypeHighlight]}>
          {message.content}
        </Markdown>
      </div>
      {message.status !== 'complete' && (
        <p role="note" className="text-xs text-amber-700">
          {NOTICES[message.status]}
        </p>
      )}
    </div>
  )
}
