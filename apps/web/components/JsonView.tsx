export function JsonView({ value }: { value: unknown }) {
  return (
    <pre className="max-h-96 overflow-auto whitespace-pre-wrap break-all border border-graphite-700 bg-graphite-950 p-3 text-xs leading-relaxed text-gray-300">
      {JSON.stringify(value, null, 2)}
    </pre>
  );
}
