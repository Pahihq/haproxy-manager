'use strict';

const supportsPasskeys = Boolean(window.PublicKeyCredential?.parseCreationOptionsFromJSON &&
    window.PublicKeyCredential?.parseRequestOptionsFromJSON && window.PublicKeyCredential?.prototype.toJSON);

async function usePasskey(send, register) {
    const {request, options} = await send('options', {});
    const credential = register
        ? await navigator.credentials.create({publicKey: PublicKeyCredential.parseCreationOptionsFromJSON(options)})
        : await navigator.credentials.get({publicKey: PublicKeyCredential.parseRequestOptionsFromJSON(options)});
    if (!credential) throw new Error('Действие отменено.');
    return send('finish', {request, credential: credential.toJSON()});
}
