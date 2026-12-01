// FileReader instead of File.text(): it works in every browser and in the test environment.
export function readFileAsText(file: File): Promise<string> {
  return new Promise((resolve, reject) => {
    const reader = new FileReader()
    reader.onload = () => resolve(String(reader.result ?? ''))
    reader.onerror = () => reject(new Error(`Could not read the file ${file.name}.`))
    reader.readAsText(file, 'utf-8')
  })
}
