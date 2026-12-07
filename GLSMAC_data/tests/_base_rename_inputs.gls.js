return () => {
 let labels = '#LABELS\n1131\n';
 for (let i = 0; i < 1131; i++) { labels += (i == 101 ? 'OK' : (i == 102 ? 'Cancel' : 'Fixture label ' + #to_string(i))) + '\n'; }
 return {profile: 'stacked', initial_base: {name: 'Gaia\'s Landing', workers: 0, doctors: 1, worked_tiles: 0, nutrients: 0, minerals: 9}, sources: [
  {name: 'script.txt', source: '#RENAME\n#xs 440\n#caption Fixture Archivist\nChoose title for $BASENAME0?\n\nTag:\n\n'},
  {name: 'xscript.txt', source: '#RENAME\n#caption Other Archivist\nOther title for $BASENAME0?\n\nOther:\n'},
  {name: 'labels.txt', source: labels},
 ]};
};
