-- Dec 12 District B Clean Up Day: sites changed to Gert Town (top priority) and Broadmoor
UPDATE events SET
  note = 'Gert Town is the top priority this time. Sewerage & Water Board vac trucks have been requested for both sites.',
  locations = '[{"name":"Gert Town","place":"Norwood Thompson Park","address":"7200 Forshey St","lat":29.95936,"lon":-90.11009},{"name":"Broadmoor","place":"Rosa F. Keller Library & Community Center","address":"4300 S Broad St","lat":29.948798,"lon":-90.103544}]'
WHERE title = 'District B Neighborhood Clean Up Day' AND date = '2026-12-12';
