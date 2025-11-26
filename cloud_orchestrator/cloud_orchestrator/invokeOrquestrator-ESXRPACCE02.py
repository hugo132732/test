import requests
import json
import logging

'''
1.1- POST para obtener el bearer
    def postBearer(tenancyName, usernameOrEmailAddress, password). Devuelve el bearer de la autenticacion para la conexión.
        tenancyName
        usernameOrEmailAddress
        password

"https://platform.uipath.com/api/Account/Authenticate"

'''


class NoItemEnColaException(Exception):
    pass


def postBearer(urlOrquestador, tenancyName, usernameOrEmailAddress, password):
    task = {'tenancyName': tenancyName, 'usernameOrEmailAddress': usernameOrEmailAddress, 'password': password}
    headers = {'Content-Type': 'application/json', 'Accept': 'application/json', 'X-XSRF-TOKEN': 'null'}
    url = urlOrquestador + '/api/Account/Authenticate'

    # # logging.info('headers: %s task: %s url: %s', task, headers, url)
    # resp = requests.post('https://platform.uipath.com/api/Account/Authenticate', headers = headers, json = task)
    resp = requests.post(url, headers=headers, json=task, verify=False)
    if resp.status_code != 200:
        result = None
        logging.error('POST /tasks/ {}'.format(resp.status_code))
    else:
        result = resp.json()['result']

    return result


'''
1.2.1 POST para obtener el token
    def postToken(refresh_token, client_id). Devuelve el id_token para la conexión para los datos refresh_token, client_id.

    "https://account.uipath.com/oauth/token"
'''


def postToken(refresh_token, client_id):
    task = {'grant_type': 'refresh_token', 'refresh_token': refresh_token, 'client_id': client_id}
    headers = {'Content-Type': 'application/json', 'X-XSRF-TOKEN': 'null'}
    url = 'https://account.uipath.com/oauth/token'
    # resp = requests.post('https://account.uipath.com/oauth/token', headers = headers, json = task)
    resp = requests.post(url, json=task, verify=False)
    if resp.status_code != 200:
        result = None
        logging.error('POST /tasks/ {}'.format(resp.status_code))
    else:
        # logging.info('rrrespuesta ' + resp.text)
        result = (resp.json()['access_token'], resp.json()['id_token'])

    return result


'''
1.2.2 GET para obtener el instanceName

    def getIdTenant(id_token, refresh_token, client_id, cloudAccess, tenantName). Obtiene el Id del tenant.
    Recibe como parámetros
        id_token
        refresh_token
        client_id
        cloudAccess
        tenantName

    "https://platform.uipath.com/cloudrpa/api/account/Oesia/getAllServiceInstances"
'''


def getIdTenant(urlOrquestador, id_token, access_token, refresh_token, client_id, cloudAccess, tenantName):
    # url = 'https://platform.uipath.com/cloudrpa/api/account/'+cloudAccess+'/getAllServiceInstances'
    url = urlOrquestador + '/cloudrpa/api/account/' + cloudAccess + '/getAllServiceInstances'
    headers = {'Content-Type': 'application/json', 'Authorization': 'Bearer ' + id_token}
    task = {'grant_type': 'refresh_token', 'refresh_token': refresh_token, 'client_id': client_id}

    resp = requests.get(url, headers=headers, json=task, verify=False)
    if resp.status_code != 200:
        result = None
        logging.error('GET /tasks/ {}'.format(resp.status_code))
    else:
        for item in resp.json():
            result = item['serviceInstanceLogicalName']

    return result


'''
2.- GET para obtener el keyrelease

    def getKeyRelease(headers, nombrePaquete). Devuelve el key del proceso a ejecutar.
    Recibe como parámetros:
        headers: El header que le enviaremos al get
        nombrePaquete: Nombre del proceso en el orquestador.

    "https://platform.uipath.com/odata/Releases?$filter=ProcessKey%%20eq%%20'%NombrePaquete%'"

'''


def getKeyRelease(urlOrquestador, headers, nombrePaquete, account_logical_name, tenant):
    url = f'{urlOrquestador}/{account_logical_name}/{tenant}/odata/Releases'
    # resp = requests.get('https://platform.uipath.com/odata/Releases', headers = headers)
    resp = requests.get(url, headers=headers, verify=False)

    if resp.status_code != 200:
        logging.error('GET /tasks/ {}'.format(resp.status_code))
        return None

    data = resp.json()['value']

    for item in data:
        if item['ProcessKey'] == nombrePaquete:
            return item['Key']


'''
3.- GET para obtener el id del robot

    def getIdRobot(headers, nombreRobot). Devuelve el Id del robot.
    Recibe como parámetros:
        headers: El header que le enviaremos al get
        nombreRobot: Nombre del robot en el orquestador.

    "https://platform.uipath.com/odata/Robots?$filter=Name%%20eq%%20'%NombreRobot%'"

'''


def getIdRobot(urlOrquestador, headers, nombreRobot, account_logical_name, tenant, organization_unit_id):
    url = f'{urlOrquestador}/{account_logical_name}/{tenant}/odata/Robots'
    # resp = requests.get('https://platform.uipath.com/odata/Robots', headers = headers)
    headers['X-UIPATH-OrganizationUnitId'] = organization_unit_id
    resp = requests.get(url, headers=headers, verify=False)

    if resp.status_code != 200:
        logging.error('GET /tasks/ {}'.format(resp.status_code))
        return None

    for item in resp.json()['value']:
        if item['Name'] == nombreRobot:
            # logging.debug('Id de robot obtenido ', item['Id'])
            return item['Id']
    return None


'''

4.- POST para lanzar el job

    def postStartJobs(headers, keyRelease, IdRobot). Lanza la ejecución de un job en el robot.

    Recibe como parámetros:
        headers: El header que le enviaremos al post.

        keyRelease: Key del proceso en el orquestador.
        IdRobot: Id del robot donde se ejecutará el proceso.

    devuelve -4 en caso de error. 0 si no hay error.

    "https://platform.uipath.com/odata/Jobs/UiPath.Server.Configuration.OData.StartJobs"
'''


def postStartJobs(urlOrquestador, headers, keyRelease, IdRobot, account_logical_name, tenant, organization_unit_id):
    params = {'startInfo': {'ReleaseKey': keyRelease,
                            'RobotIds': [IdRobot],
                            'Strategy': 'Specific',
                            'NoOfRobots': 0,
                            'Source': 'Manual'}}

    url = f'{urlOrquestador}/{account_logical_name}/{tenant}/odata/Jobs/UiPath.Server.Configuration.OData.StartJobs'
    # resp = requests.post('https://platform.uipath.com/odata/Jobs/UiPath.Server.Configuration.OData.StartJobs', headers = headers, json = params)
    headers['X-UIPATH-OrganizationUnitId'] = organization_unit_id
    resp = requests.post(url, headers=headers, json=params, verify=False)

    if resp.status_code == 201:
        # logging.info('Proceso de homologacion lanzado en el orquestador ' + urlOrquestador)
        return True
    else:
        logging.error('POST /tasks/ {}'.format(resp.status_code))
        # logging.info(resp.json())
        return False


'''

5.- POST para encolar un item

    def postAddToQueue(urlOrquestador, headers, queue, jsonString):

    Recibe como parámetros:
        urlOrquestador
        headers: El header que le enviaremos al post.
        queue: Nombre de la cola en el orquestador

    devuelve -5 en caso de error. 0 si no hay error.

    "https://platform.uipath.com/odata/Queues/UiPathODataSvc.AddQueueItem"

'''


def postAddToQueue(urlOrquestador, account_logical_name, tenant, organization_unit_id, headers, queue, id, values_dict):
    # logging.debug('Se añade el item a la cola del orquestador ' + urlOrquestador + ' ' + queue + ' ' + jsonString)
    # proveedor = json.loads(jsonString)['proveedor']
    # logging.info('Se añade el item para el proveedor ' + proveedor)

    # newJsonString = re.sub('"', '\\"', jsonString)
    # newJsonString = re.sub("\"", "'", jsonString)

    url = f'{urlOrquestador}/{account_logical_name}/{tenant}/odata/Queues/UiPathODataSvc.AddQueueItem'
    #   se inserta en la cola con caracteres espapados ??
    # params = '{ "itemData": {"Name": "' + queue + '", "Priority": "Normal", "Reference":  "' + id + '", "SpecificContent": {"parameters": ' + json.dumps(values_dict) + ' }}}'
    headers['X-UIPATH-OrganizationUnitId'] = organization_unit_id
    params = {
        'itemData': {
            'Name': queue,
            'Priority': 'Normal',
            'Reference': id,
            'SpecificContent': {'parameters': str(values_dict).replace('None', 'null')}
        }
    }

    # logging.info(url + ', headers = ' + json.dumps(headers) + ', json= ' + json.dumps(params))
    # resp = requests.post(url, headers = headers, json = json.loads(params))
    resp = requests.post(url, headers=headers, json=params, verify=False)
    if resp.status_code == 201:
        logging.info('item encolado en el orquestador ' + urlOrquestador + ' ' + queue + ' ' + str(values_dict))
        return 0
    else:
        logging.error('POST /tasks/ {}'.format(resp.content))
        # logging.info(resp.json())
        return -5


'''
    def invokeOrquestrator(configOrquestrator). Proceso que realizará las llamadas a rest api para conseguir los datos del job en el orquestador
        para después poder ejecutarlo.
    Recibe como parámetro el diccionario de datos con lo siguiente:
        [OPCIÓN TENANT/USUARIO]
        usuario: Nombre del usuario en el orquestador
        credentials: Nombre de las credenciales windows en la máquina de ejecución del proceso.

        [OPCIÓN CLOUD]
        client_id: clien_id para la conexión rest/api
        refresh_token: refresh_token  para la conexión rest/api
        cloudAccess: Nombre del acceso al orquestador cloud (instancia?)

        [COMÚN]
        tenant: Nombre del tenant en el orquestador
        nombrePaquete: Nombre del paquete a ejecutar para el proyecto
        nombreRobot: Nombre del robot

    Devuelve:
        resultado:
        IdItem: Id del item insertado en la cola.
'''


def invokeOrquestrator_up(configOrquestrator, nif, values_dict, queue_name):
    import json

    tenant = None
    bearer = None
    headers = None
    # print("Subiendo item a la cola...")

    # logging.info(json.dumps(configOrquestrator))

    if 'account_logical_name' not in configOrquestrator:
        tenant = configOrquestrator["tenant"]
        usuario = configOrquestrator["usuario"]
        credentials = configOrquestrator["credentials"]
    elif 'client_id' in configOrquestrator:
        # print("1")
        client_id = configOrquestrator["client_id"]
        refresh_token = configOrquestrator["refresh_token"]
    else:
        logging.error('La cosa está muy mala. Revisa la configuración del orquestador para el proyecto')

    urlOrquestador = configOrquestrator["url_orchestrator"]

    if tenant is not None:
        # print("2")
        # logging.info('buscamos bearer de ' + str(credentials) + ' para el usuario ' + str(usuario))
        bearer = postBearer(urlOrquestador, tenant, usuario, credentials)
        if bearer is None:
            return None
        else:
            headers = {"Accept": "application/json", "Authorization": "Bearer " + bearer}
    else:
        # print("3")
        # logging.info('buscamos access_token')
        (access_token, id_token) = postToken(refresh_token, client_id)
        if access_token is None or id_token is None:
            return None
        else:
            # print("4")
            # logging.debug('buscamos id_tenant')
            id_tenant = configOrquestrator['tenant']

            if id_tenant is None:
                return None
            else:
                # print("Subido :)")
                headers = {"Accept": "application/json", "X-UIPATH-TenantName": id_tenant,
                           "Authorization": "Bearer " + access_token}

    if not bearer and not access_token:
        logging.error('Error al obtener los datos de conexión con el orquestador')
        return None

    respOrquestador = postAddToQueue(urlOrquestador, configOrquestrator['account_logical_name'], configOrquestrator['tenant'], configOrquestrator['organization_unit_id'], headers, queue_name, nif, values_dict)

    if respOrquestador == 0:
        # print("Subido")
        return 0
    else:
        return -1


'''
6.- GET para obtener estado de item en la cola
    def getItemQueue(urlOrquestador, headers, IdQueue):. Devuelve el estado del item en la cola de la cola.
    Recibe como parámetros:
        headers: El header que le enviaremos al get
        Idqueue: Id de la cola.
        urlOrquestador: Url.

    "https://platform.uipath.com/odata/Robots?$filter=Name%%20eq%%20'%NombreRobot%'"

'''


def deleteItemQueue(urlOrquestador, organization_unit_id, headers, RowVersion, Id):
    url = urlOrquestador + '/kpmgservice/kpmg/odata/QueueItems/UiPathODataSvc.DeleteBulk'

    params = '{ "queueItems":[ {"RowVersion": "' + RowVersion + '"  , "Id": ' + str(Id) + '}]}'

    # logging.info(url + ', headers = ' + str(headers) + ', json= ' + str(params))
    headers['X-UIPATH-OrganizationUnitId'] = organization_unit_id
    resp = requests.post(url, headers=headers, json=json.loads(params), verify=False)
    if resp.status_code == 200:
        # logging.info('item borrado')
        return True
    else:
        logging.error('POST /tasks/ {}'.format(resp.status_code))
        # logging.info(resp.json())
        return False


def getItemQueue(urlOrquestador, account_logical_name, tenant, organization_unit_id, headers, IdQueue):
    url =f'{urlOrquestador}/{account_logical_name}/{tenant}/odata/QueueItems?$filter=QueueDefinitionId%20eq%20' + str(
        IdQueue) + "%20and%20Status%20eq%20'New'&$orderby=CreationTime&$top=1"

    resp = requests.get(url, headers=headers, verify=False)

    if resp.status_code != 200:
        logging.error('GET /tasks/ {}'.format(resp.status_code))
        return None

    item = resp.json()['value'][0] if resp.json()['value'] else None
    if not item:
        # print("no hay item nuevo en la cola")
        raise NoItemEnColaException({"message": "No hay items en la cola"})
        # logging.info('No hay items para procesar en la cola')
    deleteItemQueue(urlOrquestador, organization_unit_id, headers, item['RowVersion'], item['Id'])
    # params = re.sub('\\\*["\']', '"', item['SpecificContent']['parameters'])
    try:
        report = json.loads(item['SpecificContent']['parameters'].replace("'", '"').replace('\\"', '"'))
    except ValueError as ex:
        logging.error(item['SpecificContent']['parameters'].replace("'", '"').replace('\\"', '"'))
        raise ValueError(ex)
    return report


'''
6.- GET para obtener el id de la cola
    def getItemQueue(urlOrquestador, headers, IdQueue):. Devuelve el Id de la cola.
    Recibe como parámetros:
        headers: El header que le enviaremos al get
        queue: nombre de la cola.
        urlOrquestador: Url.

    "https://platform.uipath.com/odata/Robots?$filter=Name%%20eq%%20'%NombreRobot%'"

'''


def getIdQueue(urlOrquestador, account_logical_name, tenant, headers, queue):
    url = f'{urlOrquestador}/{account_logical_name}/{tenant}/odata/QueueDefinitions'
    resp = requests.get(url, headers=headers, verify=False)
    if resp.status_code != 200:
        # logging.error('GET /tasks/ {}'.format(resp.status_code))
        return None

    for item in resp.json()['value']:
        if item['Name'] == queue:
            # logging.debug('Id de cola obtenido ', item['Id'])
            return item['Id']
    return None


def invokeOrquestrator_down(configOrquestrator, jsonString, nombreCola):
    import json
    tenant = None
    bearer = None
    headers = None
    # print('Comprobando item a la cola...')

    # logging.info(json.dumps(configOrquestrator))

    if 'account_logical_name' not in configOrquestrator:
        tenant = configOrquestrator["tenant"]
        usuario = configOrquestrator["usuario"]
        credentials = configOrquestrator["credentials"]
    elif 'client_id' in configOrquestrator:
        # print("1")
        client_id = configOrquestrator["client_id"]
        refresh_token = configOrquestrator["refresh_token"]
    else:
        logging.error('La cosa está muy mala. Revisa la configuración del orquestador para el proyecto')

    urlOrquestador = configOrquestrator["url_orchestrator"]
    #nombreCola = configOrquestrator["queueName_csv"]

    if tenant is not None:
        # print("2")
        # logging.info('buscamos bearer de ' + str(credentials) + ' para el usuario ' + str(usuario))
        bearer = postBearer(urlOrquestador, tenant, usuario, credentials)
        if bearer is None:
            return None
        else:
            headers = {"Accept": "application/json", "Authorization": "Bearer " + bearer}
    else:
        # print("3")
        # logging.info('buscamos access_token')
        (access_token, id_token) = postToken(refresh_token, client_id)
        if access_token is None or id_token is None:
            return None
        else:
            # print("4")
            # logging.debug('buscamos id_tenant')
            id_tenant = configOrquestrator['tenant']
            if id_tenant is None:
                return None
            else:
                headers = {"Accept": "application/json", "X-UIPATH-TenantName": id_tenant,
                           "Authorization": "Bearer " + access_token}

    if not bearer and not access_token:
        logging.error('Error al obtener los datos de conexión con el orquestador')
        return None

    idQueue = getIdQueue(urlOrquestador, configOrquestrator['account_logical_name'], configOrquestrator['tenant'], headers, nombreCola)
    # print("Cola existente, id_de_la_cola_Detectado: ", idQueue)
    return getItemQueue(urlOrquestador, configOrquestrator['account_logical_name'], configOrquestrator['tenant'], configOrquestrator['organization_unit_id'], headers, idQueue)


def start_job(configOrquestrator, package_name, robot_name):
    import json

    tenant = None
    bearer = None
    headers = None
    # print("Subiendo item a la cola...")

    # logging.info(json.dumps(configOrquestrator))

    if 'account_logical_name' not in configOrquestrator:
        tenant = configOrquestrator["tenant"]
        usuario = configOrquestrator["usuario"]
        credentials = configOrquestrator["credentials"]
    elif 'client_id' in configOrquestrator:
        # print("1")
        client_id = configOrquestrator["client_id"]
        refresh_token = configOrquestrator["refresh_token"]
    else:
        logging.error('La cosa está muy mala. Revisa la configuración del orquestador para el proyecto')

    urlOrquestador = configOrquestrator["url_orchestrator"]

    if tenant is not None:
        # print("2")
        # logging.info('buscamos bearer de ' + str(credentials) + ' para el usuario ' + str(usuario))
        bearer = postBearer(urlOrquestador, tenant, usuario, credentials)
        if bearer is None:
            return None
        else:
            headers = {"Accept": "application/json", "Authorization": "Bearer " + bearer}
    else:
        # print("3")
        # logging.info('buscamos access_token')
        (access_token, id_token) = postToken(refresh_token, client_id)
        if access_token is None or id_token is None:
            return None
        else:
            # print("4")
            # logging.debug('buscamos id_tenant')
            id_tenant = configOrquestrator['tenant']

            if id_tenant is None:
                return None
            else:
                # print("Subido :)")
                headers = {"Accept": "application/json", "X-UIPATH-TenantName": id_tenant,
                           "Authorization": "Bearer " + access_token}

    if not bearer and not access_token:
        logging.error('Error al obtener los datos de conexión con el orquestador')
        return None

    release_key = getKeyRelease(
        urlOrquestador,
        headers,
        package_name,
        configOrquestrator['account_logical_name'],
        configOrquestrator['tenant']
    )
    if release_key is None:
        return False
    robot_id = getIdRobot(
        urlOrquestador,
        headers,
        robot_name,
        configOrquestrator['account_logical_name'],
        configOrquestrator['tenant'],
        configOrquestrator['organization_unit_id']
    )
    if robot_id is None:
        return False
    return postStartJobs(
        urlOrquestador,
        headers,
        release_key,
        robot_id,
        configOrquestrator['account_logical_name'],
        configOrquestrator['tenant'],
        configOrquestrator['organization_unit_id']
    )

    # if respOrquestador == 0:
    #     # print("Subido")
    #     return 0
    # else:
    #     return -1

