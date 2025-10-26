// Configuration file for PouchDB app

const CONFIG = {
    localDbName: 'unemployment_local',
    remoteDbUrl: 'http://localhost:5984/countries_db',
    remoteOptions: {
        auth: {
            username: 'admin',
            password: 'mtu12345'
        }
    },
    

    sync: {
        live: true,
        retry: true,
        back_off_function: function (delay) {
            if (delay === 0) {
                return 1000;
            }
            return Math.min(delay * 2, 60000);
        }
    }
};


if (typeof module !== 'undefined' && module.exports) {
    module.exports = CONFIG;
}
