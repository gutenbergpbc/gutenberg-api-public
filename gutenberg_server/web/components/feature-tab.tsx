type FeatureTabProps = {
  featureIndex: number
  description?: string
  activationValue: number
  selected?: boolean
  onHover?: (featureIndex: number | null) => void
  onSelect?: (featureIndex: number) => void
}

export function FeatureTab({
  featureIndex,
  description,
  activationValue,
  selected = false,
  onHover,
  onSelect,
}: FeatureTabProps) {
  return (
    <button
      type="button"
      onMouseEnter={() => onHover?.(featureIndex)}
      onMouseLeave={() => onHover?.(null)}
      onClick={() => onSelect?.(featureIndex)}
      className={[
        "w-full rounded-lg border px-3 py-2 text-left transition-all duration-150",
        "hover:bg-muted/80 hover:shadow-sm",
        selected ? "border-foreground/20 bg-muted shadow-sm" : "border-transparent",
      ].join(" ")}
    >
      <div className="flex items-center justify-between gap-3">
        <span className="text-xs tabular-nums text-muted-foreground">
          #{featureIndex}
        </span>
        <span className="shrink-0 rounded-md bg-muted px-2 py-0.5 text-xs tabular-nums text-muted-foreground">
          {activationValue.toFixed(1)}
        </span>
      </div>
      <p className="mt-0.5 truncate text-sm">{description ?? `Feature ${featureIndex}`}</p>
    </button>
  )
}
