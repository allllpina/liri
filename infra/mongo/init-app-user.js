// Runs once, on the first start with an EMPTY data directory
// (docker-entrypoint-initdb.d). Creates the application user with the minimum
// privileges it needs: readWrite on its own database only.
const dbName = process.env.APP_DB_NAME;

db = db.getSiblingDB(dbName);
db.createUser({
  user: process.env.APP_DB_USER,
  pwd: process.env.APP_DB_PASSWORD,
  roles: [{ role: "readWrite", db: dbName }],
});
