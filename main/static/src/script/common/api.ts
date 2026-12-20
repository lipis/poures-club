// Calls to the JSON API (/api/...): {status: 'success', result} or an error.
export type ApiCallback<T> = (error: unknown, result?: T) => void;

export const apiCall = <T>(
  method: string,
  url: string,
  params: Record<string, string | null | undefined>,
  callback: ApiCallback<T>,
): void => {
  const query = new URLSearchParams();
  for (const [key, value] of Object.entries(params)) {
    if (value != null) query.set(key, value);
  }
  const separator = url.includes('?') ? '&' : '?';
  fetch(`${url}${separator}${query}`, {
    credentials: 'same-origin',
    headers: {Accept: 'application/json'},
    method,
  })
    .then((response) => response.json())
    .then((data: {status?: string; result?: T}) => {
      if (data.status === 'success') callback(undefined, data.result);
      else callback(data);
    })
    .catch((error: unknown) => {
      console.log('apiCall error', error);
      callback(error);
    });
};
