const fs = require('fs');
db.getSiblingDB('acmetech_sd').createUser({
  user:'acmetech_sd',
  pwd:fs.readFileSync('/segredos/mongo-app','utf8').trim(),
  roles:[{role:'readWrite',db:'acmetech_sd'}]
});
