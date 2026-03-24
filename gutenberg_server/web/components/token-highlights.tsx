interface TokenHighlightsProps {
  tokens: string[]
  values: number[]
}

function cleanToken(token: string): string {
  return token.replaceAll("\u2581", " ").replace(/^_/, " ")
}

export function TokenHighlights({ tokens, values }: TokenHighlightsProps) {
  const maxValue = Math.max(...values.filter((v) => v > 0), 1)

  return (
    <p className="text-sm leading-7" style={{ overflowWrap: "break-word", wordBreak: "break-word" }}>
      {tokens.map((token, i) => {
        const intensity = Math.min(values[i] / maxValue, 1)
        const style =
          intensity > 0
            ? {
                backgroundColor: `rgba(120, 20, 0, ${(intensity * 0.85).toFixed(2)})`,
                color: intensity > 0.5 ? "#fff" : undefined,
              }
            : undefined
        return (
          <span key={i} className="rounded-sm" style={style}>
            {cleanToken(token)}
          </span>
        )
      })}
    </p>
  )
}
