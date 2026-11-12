// Bengaluru GIS and Flood Resilience Datasets
// Center: Bengaluru (12.9716° N, 77.5946° E)

export const CITY_BOUNDS = {
  latMin: 12.80,
  latMax: 13.15,
  lonMin: 77.45,
  lonMax: 77.80,
  center: [12.9716, 77.5946],
};

export const BENGALURU_HUBS = [
  { id: "1", name: "Majestic / City Railway", lat: 12.9778, lon: 77.5713 },
  { id: "2", name: "Corporation / Hudson Circle", lat: 12.9698, lon: 77.5898 },
  { id: "3", name: "MG Road / Brigade Road", lat: 12.9756, lon: 77.6066 },
  { id: "4", name: "Indiranagar 100ft Rd", lat: 12.9784, lon: 77.6408 },
  { id: "5", name: "Domlur / Inner Ring Rd", lat: 12.9610, lon: 77.6387 },
  { id: "6", name: "Marathahalli Junction", lat: 12.9562, lon: 77.7011 },
  { id: "7", name: "Whitefield Hope Farm", lat: 12.9840, lon: 77.7510 },
  { id: "8", name: "Bellandur Ecospace ORR", lat: 12.9260, lon: 77.6760, floodProne: true },
  { id: "9", name: "Silk Board Junction", lat: 12.9172, lon: 77.6229, floodProne: true },
  { id: "10", name: "Electronic City Toll", lat: 12.8452, lon: 77.6602 },
  { id: "11", name: "BTM Layout Udupi Garden", lat: 12.9166, lon: 77.6101 },
  { id: "12", name: "Jayadeva Flyover", lat: 12.9180, lon: 77.6000, floodProne: true },
  { id: "13", name: "Dairy Circle / Bannerghatta Rd", lat: 12.9385, lon: 77.6015 },
  { id: "14", name: "South End Circle Jayanagar", lat: 12.9360, lon: 77.5790 },
  { id: "15", name: "Lalbagh Main Gate", lat: 12.9507, lon: 77.5847 },
  { id: "16", name: "KR Market / Town Hall", lat: 12.9634, lon: 77.5772 },
  { id: "17", name: "Sirsi Circle / Mysore Rd Flyover", lat: 12.9560, lon: 77.5500, floodProne: true },
  { id: "18", name: "Nayandahalli Junction", lat: 12.9420, lon: 77.5230, floodProne: true },
  { id: "19", name: "Kengeri Bus Terminal", lat: 12.9150, lon: 77.4850 },
  { id: "20", name: "Rajajinagar 1st Block", lat: 12.9900, lon: 77.5500, floodProne: true },
  { id: "21", name: "Yeshwanthpur Circle", lat: 13.0238, lon: 77.5508 },
  { id: "22", name: "Malleshwaram 8th Cross", lat: 13.0031, lon: 77.5702 },
  { id: "23", name: "Mekhri Circle", lat: 13.0098, lon: 77.5840 },
  { id: "24", name: "Hebbal Flyover", lat: 13.0400, lon: 77.5950, floodProne: true },
  { id: "25", name: "Manyata / Nagavara", lat: 13.0450, lon: 77.6200, floodProne: true },
  { id: "26", name: "Hennur Cross", lat: 13.0350, lon: 77.6400 },
  { id: "27", name: "Kalyan Nagar HRBR", lat: 13.0220, lon: 77.6450, floodProne: true },
  { id: "28", name: "KR Puram Hanging Bridge", lat: 13.0000, lon: 77.6950, floodProne: true },
  { id: "29", name: "Tin Factory Old Madras Rd", lat: 12.9930, lon: 77.6650 },
  { id: "30", name: "Koramangala Sony World", lat: 12.9352, lon: 77.6245, floodProne: true },
  { id: "31", name: "HSR Layout BDA Complex", lat: 12.9116, lon: 77.6389 },
  { id: "32", name: "Agara Junction", lat: 12.9220, lon: 77.6420, floodProne: true },
  { id: "33", name: "Rainbow Drive Sarjapur Rd", lat: 12.9100, lon: 77.6830, floodProne: true },
  { id: "34", name: "Yelahanka Kogilu Cross", lat: 13.1000, lon: 77.6100 },
  { id: "35", name: "Vidyaranyapura Main", lat: 13.0800, lon: 77.5600 },
  { id: "36", name: "Banashankari Bus Stand", lat: 12.9155, lon: 77.5736 },
  { id: "37", name: "Yelachenahalli Metro", lat: 12.8950, lon: 77.5700 },
  { id: "38", name: "Konanakunte Cross", lat: 12.8850, lon: 77.5700 },
  { id: "39", name: "Peenya Industrial Area", lat: 13.0300, lon: 77.5250 },
  { id: "40", name: "Mahadevapura Ring Road", lat: 12.9750, lon: 77.6950, floodProne: true },
];

export const BENGALURU_HOSPITALS = [
  { id: "h1", name: "Victoria Hospital", type: "Govt Trauma & General", lat: 12.9600, lon: 77.5740, beds: 1000, phone: "080-26701150", ambulance: "108" },
  { id: "h2", name: "Bowring & Lady Curzon Hospital", type: "Govt Multi-specialty", lat: 12.9830, lon: 77.6040, beds: 700, phone: "080-25591362", ambulance: "108" },
  { id: "h3", name: "NIMHANS Emergency", type: "Neuro & Emergency Care", lat: 12.9420, lon: 77.5960, beds: 900, phone: "080-26995000", ambulance: "108" },
  { id: "h4", name: "St. John's Medical College Hospital", type: "Trauma & Tertiary Care", lat: 12.9310, lon: 77.6200, beds: 1300, phone: "080-22065000", ambulance: "108" },
  { id: "h5", name: "Manipal Hospital Old Airport Rd", type: "Emergency & Critical Care", lat: 12.9590, lon: 77.6480, beds: 600, phone: "080-25024444", ambulance: "108" },
  { id: "h6", name: "Jayadeva Institute of Cardiology", type: "Cardiac Emergency", lat: 12.9170, lon: 77.5990, beds: 1000, phone: "080-22977400", ambulance: "108" },
  { id: "h7", name: "KC General Hospital Malleshwaram", type: "General & Emergency", lat: 12.9930, lon: 77.5670, beds: 400, phone: "080-23341771", ambulance: "108" },
  { id: "h8", name: "Sakra World Hospital Bellandur", type: "Emergency & Multispecialty", lat: 12.9310, lon: 77.6830, beds: 300, phone: "080-49694969", ambulance: "108" },
  { id: "h9", name: "Vydehi Hospital Whitefield", type: "Tertiary & Trauma Center", lat: 12.9770, lon: 77.7280, beds: 1600, phone: "080-28412956", ambulance: "108" },
  { id: "h10", name: "MS Ramaiah Hospital", type: "Trauma & General", lat: 13.0300, lon: 77.5680, beds: 1200, phone: "080-23608888", ambulance: "108" },
  { id: "h11", name: "Aster CMI Hospital Hebbal", type: "Emergency & Multi-care", lat: 13.0490, lon: 77.5930, beds: 500, phone: "080-43444344", ambulance: "108" },
  { id: "h12", name: "Fortis Bannerghatta Road", type: "Emergency Care", lat: 12.8950, lon: 77.5990, beds: 400, phone: "080-66214444", ambulance: "108" },
  { id: "h13", name: "BGS Gleneagles Kengeri", type: "Super Specialty & Trauma", lat: 12.9050, lon: 77.4990, beds: 500, phone: "080-26255555", ambulance: "108" },
  { id: "h14", name: "Sanjay Gandhi Trauma Centre", type: "Orthopaedic & Trauma", lat: 12.9200, lon: 77.5970, beds: 200, phone: "080-26564516", ambulance: "108" },
  { id: "h15", name: "KR Puram General Hospital", type: "Govt Emergency Clinic", lat: 13.0050, lon: 77.6950, beds: 100, phone: "080-25612345", ambulance: "108" },
  { id: "h16", name: "Yelahanka General Hospital", type: "Govt Emergency", lat: 13.1000, lon: 77.5960, beds: 100, phone: "080-28560100", ambulance: "108" },
];

export const FLOOD_HOTSPOTS = [
  { id: "fh1", name: "Silk Board Underpass", lat: 12.9172, lon: 77.6229, severity: "High (Water > 2.5 ft)", zone: "Bommanahalli" },
  { id: "fh2", name: "Bellandur Ecospace Ring Road", lat: 12.9260, lon: 77.6760, severity: "Critical (Lake Overflow)", zone: "Mahadevapura" },
  { id: "fh3", name: "Rainbow Drive Layout", lat: 12.9100, lon: 77.6830, severity: "High (Residential Inundation)", zone: "Sarjapur" },
  { id: "fh4", name: "Koramangala 6th Block ST Bed", lat: 12.9350, lon: 77.6200, severity: "High (Primary Drain Backflow)", zone: "South" },
  { id: "fh5", name: "Nayandahalli Mysore Rd Junction", lat: 12.9420, lon: 77.5230, severity: "Medium (Underpass Flood)", zone: "West" },
  { id: "fh6", name: "Okalipuram Underpass", lat: 12.9800, lon: 77.5620, severity: "High (Railway Bridge Submersion)", zone: "Central" },
  { id: "fh7", name: "Hebbal Kempapura Junction", lat: 13.0400, lon: 77.5950, severity: "Medium (Drain Overflow)", zone: "Yelahanka" },
  { id: "fh8", name: "Manyata Tech Park Outer Gate", lat: 13.0450, lon: 77.6200, severity: "High (Nagavara Lake Runoff)", zone: "Byatarayanapura" },
  { id: "fh9", name: "KR Puram Tin Factory Underpass", lat: 12.9930, lon: 77.6650, severity: "High (Waterlogging 2 ft)", zone: "East" },
  { id: "fh10", name: "Panathur Railway Underpass", lat: 12.9350, lon: 77.7000, severity: "Critical (Vehicle Submersion)", zone: "Mahadevapura" },
  { id: "fh11", name: "Hennur Bande Main Road", lat: 13.0350, lon: 77.6400, severity: "Medium (Low-lying Runoff)", zone: "East" },
  { id: "fh12", name: "Sai Layout Horamavu", lat: 13.0330, lon: 77.6600, severity: "Critical (Stormwater Breach)", zone: "KR Puram" }
];

export const INITIAL_USER_REPORTS = [
  {
    id: "rep-1",
    type: "tree",
    title: "Fallen Gulmohar Tree Blocking 2 Lanes",
    locationName: "Indiranagar 100ft Road near 12th Main",
    lat: 12.9740,
    lon: 77.6415,
    reportedAt: "8 mins ago",
    upvotes: 19,
    status: "Active Disruption",
    severity: "High",
    blocksRoad: true
  },
  {
    id: "rep-2",
    type: "flood",
    title: "Deep Waterlogging (> 2.0 ft) Underpass",
    locationName: "Silk Board Underpass towards HSR",
    lat: 12.9172,
    lon: 77.6229,
    reportedAt: "14 mins ago",
    upvotes: 42,
    status: "Impending Block",
    severity: "Critical",
    blocksRoad: true
  },
  {
    id: "rep-3",
    type: "drain",
    title: "Stormwater Drain Overflowing onto Road",
    locationName: "Bellandur Ecospace Service Road",
    lat: 12.9260,
    lon: 77.6760,
    reportedAt: "22 mins ago",
    upvotes: 31,
    status: "Hazard Alert",
    severity: "High",
    blocksRoad: true
  },
  {
    id: "rep-4",
    type: "traffic",
    title: "Stalled BMTC Bus in Knee-deep Water",
    locationName: "Mysore Road Near Gali Anjaneya Temple",
    lat: 12.9450,
    lon: 77.5350,
    reportedAt: "30 mins ago",
    upvotes: 15,
    status: "Traffic Halted",
    severity: "Medium",
    blocksRoad: true
  }
];

export const BENGALURU_LAKES = [
  { name: "Bellandur Lake", lat: 12.9350, lon: 77.6650, radius: 1000 },
  { name: "Varthur Lake", lat: 12.9450, lon: 77.7400, radius: 850 },
  { name: "Hebbal Lake", lat: 13.0450, lon: 77.5900, radius: 650 },
  { name: "Ulsoor Lake", lat: 12.9820, lon: 77.6200, radius: 550 },
  { name: "Madiwala Lake", lat: 12.9080, lon: 77.6170, radius: 700 },
  { name: "Agara Lake", lat: 12.9220, lon: 77.6420, radius: 450 },
  { name: "Sankey Tank", lat: 13.0100, lon: 77.5750, radius: 350 },
  { name: "Nagavara Lake", lat: 13.0400, lon: 77.6100, radius: 500 },
];

