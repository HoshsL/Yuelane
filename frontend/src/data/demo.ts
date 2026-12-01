import type { PerspectiveReport } from "../types/labs";

export const SYNTAX_SAMPLE =
  "Although attention is often described as a scarce resource, research on sustained reading suggests that the ability to focus is shaped by practice, not merely inherited.";

export const MIRROR_SAMPLE = {
  title: "Slow reading builds durable attention",
  text: [
    "Although digital tools make information immediately available, sustained attention remains a significant challenge for many learners.",
    "A 2026 study of 1,240 university students found that participants who read for 24 minutes without notifications recalled approximately 28% more of the central argument.",
    "The researchers consequently recommend short, distraction-free reading sessions in order to strengthen focus over time.",
  ].join(" "),
};

export const PERSPECTIVE_EVENT = "Northport approves a congestion charge trial";

export const PERSPECTIVE_REPORTS: PerspectiveReport[] = [
  {
    id: "northport-civic",
    source: "Northport Civic Journal",
    title: "City approves 18-month congestion charge trial",
    url: "https://example.com/northport-civic",
    text: [
      "Northport approved an 18-month congestion charge trial on 12 March 2027.",
      "The $4.20 daily charge aims to reduce traffic in the harbour district by 28%.",
      "City officials expect the policy to raise $36 million for public transport and describe it as a promising step toward cleaner air.",
      "The programme will include exemptions for residents and delivery vehicles.",
    ].join(" "),
  },
  {
    id: "northport-guardian",
    source: "The Coastal Guardian",
    title: "Traffic plan raises concerns about fairness",
    url: "https://example.com/coastal-guardian",
    text: [
      "Northport will begin an 18-month congestion charge trial on 12 March 2027, with a $4.20 daily fee in the harbour district.",
      "Supporters say the measure could cut traffic by 28%, but community groups are concerned that lower-income drivers may carry a disproportionate cost.",
      "Critics also warn that traffic could move to nearby neighbourhoods unless the city monitors alternative routes carefully.",
      "The city says the trial will raise an estimated $36 million for public transport.",
    ].join(" "),
  },
  {
    id: "northport-business",
    source: "Northport Business Brief",
    title: "Businesses weigh transport funding against delivery costs",
    url: "https://example.com/business-brief",
    text: [
      "The 18-month congestion charge trial starts on 12 March 2027 and charges $4.20 per day.",
      "Business groups support the expected $36 million investment in public transport, yet small retailers worry about delivery costs and slower trade.",
      "The approved plan expects a 28% reduction in harbour district traffic, though the actual effect remains uncertain.",
      "Analysts say the city should publish monthly data and protect essential deliveries.",
    ].join(" "),
  },
];

export const INDEPENDENCE_DEFAULTS = {
  unaided_accuracy: 68,
  vocabulary_coverage: 76,
  reading_speed_wpm: 145,
  transfer_accuracy: 62,
  assistance_dependency: 48,
};
