// Answers for the guided report form. Keys must match api/app/services/report_rules.py (a test there pins them).
export interface Choice { key: string; label: string; hint?: string }

export const SEVERITY: Choice[] = [
  { key: "small", label: "Minor", hint: "A few bags or scattered litter, under 1 m²" },
  { key: "medium", label: "Moderate", hint: "A noticeable heap, about the size of an auto-rickshaw (1 to 5 m²)" },
  { key: "large", label: "Severe", hint: "Footpath blocked or road edge piled up (5 to 20 m²)" },
  { key: "massive", label: "Critical", hint: "A major dumpsite covering a plot or a stretch of road (20 m² or more)" },
];
export const WASTE: Choice[] = [
  { key: "household", label: "Household waste" }, { key: "construction", label: "Construction debris" },
  { key: "mixed", label: "Mixed waste" }, { key: "e-waste", label: "E-waste" },
  { key: "biomedical", label: "Biomedical" }, { key: "garden", label: "Tree and garden waste" },
  { key: "firecracker", label: "Firecracker waste" }, { key: "flex", label: "Flex and banners" },
];
export const COMPLAINT: Choice[] = [
  { key: "door_to_door", label: "Door-to-door collection missed" }, { key: "public_place", label: "Garbage in a public place" },
  { key: "empty_plot", label: "Garbage in an empty plot" }, { key: "cnd_waste", label: "Construction and demolition waste" },
  { key: "street_cleaning", label: "Street not swept or cleaned" }, { key: "fallen_tree", label: "Fallen tree or branch" },
  { key: "garbage_burning", label: "Garbage being burnt" }, { key: "illegal_flex", label: "Illegal flex or banner" },
];
export const labelOf = (list: Choice[], key?: string) => list.find((c) => c.key === key)?.label ?? "";
