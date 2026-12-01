interface ErrorMessageProps {
  message: string | null
}

// role="alert" makes screen readers announce the message as soon as it appears.
export function ErrorMessage({ message }: ErrorMessageProps) {
  if (!message) return null
  return (
    <p role="alert" className="error">
      {message}
    </p>
  )
}
